//! The abelian sandpile kernel module M7 runs on (ADR 0006).
//!
//! An open-boundary pile over `u32` cells: a drop adds one grain, and a site at four or more grains
//! topples, sending one to each in-grid neighbour and losing the rest at the boundary. Toppling as
//! much as the height allows is a legal set of abelian topplings, so the stable grid and the total
//! toppling count do not depend on the order the worklist visits sites in.
//!
//! The Python reference in `src/computation_atlas/sandpile.py` walks the same drops over a plain
//! list grid, a whole pass at a time. `tests/test_sandpile_differential.py` holds the two together
//! cell for cell and toppling count for toppling count (ADR 0002); it is the only definition of
//! correctness this kernel has.
//!
//! usage:
//!   ca-sandpile --lattice 24 --drops 400 --seed 13 --dump
//!   ca-sandpile --lattice 64 --window 2000 --repeats 5 --seed 13
//!   ca-sandpile --lattice 128 --window 100000 --sizes --seed 11
//!
//! `--dump` (the default) prints one JSON object with the stable grid, for the differential check.
//! `--window` fills a pile until its mean height reaches `--height`, then times `--window` drops in
//! that steady state, `--repeats` times, and prints the run as JSON. `--sizes` fills the same way but
//! prints the topplings each drop causes, in order, which is the avalanche-size sample M7 fits.

use std::process::ExitCode;
use std::time::Instant;

const DEFAULT_LATTICE: usize = 64;
const DEFAULT_DROPS: u64 = 400;
const DEFAULT_SEED: u64 = 11;
const DEFAULT_REPEATS: usize = 1;
const DEFAULT_HEIGHT: f64 = 2.05;
/// The fill stops after this many drops per cell whatever the mean height, as the probe in #131 did.
const FILL_CAP: u64 = 3;

struct Rng(u64);

impl Rng {
    /// splitmix64 seeded the way the Python reference seeds it, so a seed drops on the same cells.
    fn new(seed: u64) -> Rng {
        Rng(seed.wrapping_mul(0x2545_F491_4F6C_DD1D))
    }

    fn next(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        z ^ (z >> 31)
    }

    fn below(&mut self, n: usize) -> usize {
        (self.next() % n as u64) as usize
    }
}

struct Sandpile {
    lattice: usize,
    grid: Vec<u32>,
    stack: Vec<usize>,
    topplings: u64,
    rng: Rng,
}

impl Sandpile {
    fn new(lattice: usize, seed: u64) -> Sandpile {
        Sandpile {
            lattice,
            grid: vec![0; lattice * lattice],
            stack: Vec::new(),
            topplings: 0,
            rng: Rng::new(seed),
        }
    }

    fn drop_random(&mut self) {
        let x = self.rng.below(self.lattice);
        let y = self.rng.below(self.lattice);
        self.drop_at(x, y);
    }

    fn drop_at(&mut self, x: usize, y: usize) {
        let start = y * self.lattice + x;
        self.grid[start] += 1;
        self.relax(start);
    }

    /// Relax only the unstable sites: a worklist seeded with the cell that was just hit, and every
    /// neighbour a toppling destabilises. Nothing walks the grid.
    fn relax(&mut self, start: usize) {
        let lattice = self.lattice;
        let mut topplings = 0u64;
        self.stack.clear();
        self.stack.push(start);
        while let Some(index) = self.stack.pop() {
            let height = self.grid[index];
            if height < 4 {
                continue;
            }
            let topples = height / 4;
            // The remainder is below four, so the site itself is stable after this toppling.
            self.grid[index] = height - 4 * topples;
            topplings += topples as u64;
            let x = index % lattice;
            if x > 0 {
                self.grid[index - 1] += topples;
                self.stack.push(index - 1);
            }
            if x + 1 < lattice {
                self.grid[index + 1] += topples;
                self.stack.push(index + 1);
            }
            if index >= lattice {
                self.grid[index - lattice] += topples;
                self.stack.push(index - lattice);
            }
            if index + lattice < lattice * lattice {
                self.grid[index + lattice] += topples;
                self.stack.push(index + lattice);
            }
        }
        self.topplings += topplings;
    }

    fn mean_height(&self) -> f64 {
        self.grid.iter().map(|&height| height as f64).sum::<f64>() / self.grid.len() as f64
    }

    /// Drop until the mean height reaches `target`, checking every thousand drops, or until `cap`
    /// drops have been placed. Returns the drops used.
    fn fill_to(&mut self, target: f64, cap: u64) -> u64 {
        let mut dropped = 0;
        while dropped < cap {
            self.drop_random();
            dropped += 1;
            if dropped % 1000 == 0 && self.mean_height() >= target {
                break;
            }
        }
        dropped
    }

    fn rows_json(&self) -> String {
        let lattice = self.lattice;
        let mut out = String::from("[");
        for y in 0..lattice {
            if y > 0 {
                out.push(',');
            }
            out.push('[');
            for x in 0..lattice {
                if x > 0 {
                    out.push(',');
                }
                out.push_str(&self.grid[y * lattice + x].to_string());
            }
            out.push(']');
        }
        out.push(']');
        out
    }
}

fn dump_json(pile: &Sandpile, lattice: usize, drops: u64, seed: u64) -> String {
    format!(
        "{{\"lattice\": {lattice}, \"drops\": {drops}, \"seed\": {seed}, \
         \"topplings\": {}, \"mean_height\": {:.6}, \"rows\": {}}}",
        pile.topplings,
        pile.mean_height(),
        pile.rows_json()
    )
}

fn sizes_json(lattice: usize, drops: u64, seed: u64, height: f64) -> String {
    let cap = FILL_CAP * (lattice * lattice) as u64;
    let mut pile = Sandpile::new(lattice, seed);
    let fill_drops = pile.fill_to(height, cap);
    let mean_height = pile.mean_height();
    let mut sizes = Vec::with_capacity(drops as usize);
    for _ in 0..drops {
        let before = pile.topplings;
        pile.drop_random();
        sizes.push(pile.topplings - before);
    }
    let sizes: Vec<String> = sizes.iter().map(u64::to_string).collect();
    format!(
        "{{\"lattice\": {lattice}, \"seed\": {seed}, \"fill_drops\": {fill_drops}, \
         \"mean_height\": {mean_height:.6}, \"drops\": {drops}, \"sizes\": [{}]}}",
        sizes.join(",")
    )
}

fn measure(lattice: usize, window: u64, repeats: usize, seed: u64, height: f64) -> String {
    let cap = FILL_CAP * (lattice * lattice) as u64;
    let mut fill_drops = 0;
    let mut fill_seconds = 0.0;
    let mut steady_height = 0.0;
    let mut runs = Vec::new();
    for repeat in 0..repeats {
        let mut pile = Sandpile::new(lattice, seed);
        let started = Instant::now();
        let dropped = pile.fill_to(height, cap);
        let fill = started.elapsed().as_secs_f64();
        if repeat == 0 {
            fill_drops = dropped;
            fill_seconds = fill;
            steady_height = pile.mean_height();
        }
        let timed = Instant::now();
        for _ in 0..window {
            pile.drop_random();
        }
        let seconds = timed.elapsed().as_secs_f64();
        runs.push(format!(
            "{{\"seconds\": {seconds:.6}, \"us_per_drop\": {:.1}, \"topplings\": {}, \
             \"mean_height\": {:.6}}}",
            seconds * 1e6 / window as f64,
            pile.topplings,
            pile.mean_height()
        ));
    }
    format!(
        "{{\"lattice\": {lattice}, \"seed\": {seed}, \"fill_drops\": {fill_drops}, \
         \"fill_seconds\": {fill_seconds:.3}, \"mean_height\": {steady_height:.6}, \
         \"window\": {window}, \"runs\": [{}]}}",
        runs.join(", ")
    )
}

fn parse<T: std::str::FromStr>(text: String, flag: &str) -> Result<T, String> {
    text.parse().map_err(|_| format!("{flag} expects a number"))
}

fn run() -> Result<(), String> {
    let mut lattice = DEFAULT_LATTICE;
    let mut drops = DEFAULT_DROPS;
    let mut seed = DEFAULT_SEED;
    let mut window = 0;
    let mut repeats = DEFAULT_REPEATS;
    let mut height = DEFAULT_HEIGHT;
    let mut dump = false;
    let mut sizes = false;
    let mut iter = std::env::args().skip(1);
    while let Some(flag) = iter.next() {
        let mut value = || iter.next().ok_or_else(|| format!("{flag} needs a value"));
        match flag.as_str() {
            "--lattice" => lattice = parse(value()?, "--lattice")?,
            "--drops" => drops = parse(value()?, "--drops")?,
            "--seed" => seed = parse(value()?, "--seed")?,
            "--window" => window = parse(value()?, "--window")?,
            "--repeats" => repeats = parse(value()?, "--repeats")?,
            "--height" => height = parse(value()?, "--height")?,
            "--dump" => dump = true,
            "--sizes" => sizes = true,
            other => return Err(format!("unknown flag {other}")),
        }
    }
    if lattice == 0 {
        return Err(String::from("--lattice must be at least 1"));
    }
    if dump && (sizes || window > 0) {
        return Err(String::from(
            "--dump, --sizes and --window are different modes; ask for one",
        ));
    }
    if sizes && window == 0 {
        return Err(String::from("--sizes needs --window for the number of drops"));
    }
    if window > 0 {
        if repeats == 0 {
            return Err(String::from("--repeats must be at least 1"));
        }
        if sizes {
            println!("{}", sizes_json(lattice, window, seed, height));
        } else {
            println!("{}", measure(lattice, window, repeats, seed, height));
        }
    } else {
        let mut pile = Sandpile::new(lattice, seed);
        for _ in 0..drops {
            pile.drop_random();
        }
        println!("{}", dump_json(&pile, lattice, drops, seed));
    }
    Ok(())
}

fn main() -> ExitCode {
    match run() {
        Ok(()) => ExitCode::SUCCESS,
        Err(error) => {
            eprintln!("ca-sandpile: {error}");
            ExitCode::FAILURE
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_centre_topple_sends_one_grain_to_each_neighbour() {
        let mut pile = Sandpile::new(3, 0);
        pile.drop_at(1, 1);
        pile.drop_at(1, 1);
        pile.drop_at(1, 1);
        pile.drop_at(1, 1);
        assert_eq!(pile.topplings, 1);
        assert_eq!(pile.grid, [0, 1, 0, 1, 0, 1, 0, 1, 0]);
        assert_eq!(pile.mean_height(), 4.0 / 9.0);
    }

    #[test]
    fn a_corner_topple_loses_what_it_sends_outside() {
        let mut pile = Sandpile::new(3, 0);
        for _ in 0..4 {
            pile.drop_at(0, 0);
        }
        assert_eq!(pile.topplings, 1);
        assert_eq!(pile.grid, [0, 1, 0, 1, 0, 0, 0, 0, 0]);
    }

    #[test]
    fn the_same_seed_drops_on_the_same_cells() {
        let mut first = Sandpile::new(12, 7);
        let mut second = Sandpile::new(12, 7);
        for _ in 0..200 {
            first.drop_random();
            second.drop_random();
        }
        assert_eq!(first.grid, second.grid);
        assert_eq!(first.topplings, second.topplings);
    }

    #[test]
    fn the_worklist_reaches_a_stable_grid() {
        let mut pile = Sandpile::new(8, 3);
        for _ in 0..2_000 {
            pile.drop_random();
        }
        assert!(pile.grid.iter().all(|&height| height < 4));
    }
}
