#!/usr/bin/env bash

set -euo pipefail

export DEBIAN_FRONTEND=noninteractive

# Install basic runtime prerequisites.
apt-get update

apt-get install -y \
    ca-certificates \
    curl \
    unzip \
    openssl

# Configure the official Docker APT repository.
install -m 0755 -d /etc/apt/keyrings

curl -fsSL \
    https://download.docker.com/linux/ubuntu/gpg \
    -o /etc/apt/keyrings/docker.asc

chmod a+r /etc/apt/keyrings/docker.asc

. /etc/os-release

cat > /etc/apt/sources.list.d/docker.list <<EOF
deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu ${VERSION_CODENAME} stable
EOF

apt-get update

apt-get install -y \
    docker-ce \
    docker-ce-cli \
    containerd.io \
    docker-buildx-plugin \
    docker-compose-plugin

systemctl enable --now docker

# Install AWS CLI v2 for the AMD64 EC2 instance.
if ! command -v aws >/dev/null 2>&1; then
    INSTALL_DIR="$(mktemp -d)"

    curl -fL \
        https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip \
        -o "$INSTALL_DIR/awscliv2.zip"

    unzip -q \
        "$INSTALL_DIR/awscliv2.zip" \
        -d "$INSTALL_DIR"

    "$INSTALL_DIR/aws/install"

    rm -rf "$INSTALL_DIR"
fi

# Ensure the Systems Manager Agent is available.
if snap list amazon-ssm-agent >/dev/null 2>&1; then
    snap start --enable amazon-ssm-agent
elif systemctl cat amazon-ssm-agent.service >/dev/null 2>&1; then
    systemctl enable --now amazon-ssm-agent
else
    snap install amazon-ssm-agent --classic
    snap start --enable amazon-ssm-agent
fi

# Create a protected deployment directory.
install -d -m 700 /opt/dc-tennis-connect

docker --version
docker compose version
aws --version

touch /opt/dc-tennis-connect/bootstrap-complete

echo "PASS: EC2 runtime bootstrap completed"