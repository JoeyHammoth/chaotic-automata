# The Python feature installs pipx unpinned, then makes ${PIPX_HOME} group-writable so the tools it
# installs are shared with the container user. pipx 1.19.3 added a `changeable_by_others` check on that
# same directory and now refuses to write its shared libraries into it, which fails the image build
# before any repository check runs (#152).
#
# Pre-installing an older pipx here makes the feature's `if ! type pipx` branch skip its own
# self-install; the tools it installs afterwards run on this one. The pin can go when the feature
# installs a pipx that tolerates the permissions the feature sets.
FROM mcr.microsoft.com/devcontainers/base:ubuntu-24.04

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 python3-venv python3-pip \
    && rm -rf /var/lib/apt/lists/* \
    && pip3 install --break-system-packages --no-cache-dir "pipx<1.19.3" \
    && PIPX_HOME=/usr/local/py-utils PIPX_BIN_DIR=/usr/local/py-utils/bin \
        pipx install "pipx<1.19.3"
