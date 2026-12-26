FROM node:22-bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends python3 curl jq nmap netcat-openbsd iproute2 procps ca-certificates && rm -rf /var/lib/apt/lists/*
ARG PI_VERSION=1.10.0
RUN npm install -g @earendil-works/pi-coding-agent@${PI_VERSION} && npm cache clean --force
RUN usermod -l dev -d /home/dev -m node && groupmod -n dev node
WORKDIR /home/dev/project
