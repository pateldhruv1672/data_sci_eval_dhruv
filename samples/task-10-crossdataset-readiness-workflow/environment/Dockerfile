FROM python:3.11-slim
WORKDIR /workspace
RUN apt-get update && apt-get install -y --no-install-recommends bash coreutils findutils && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir pandas==2.2.3 numpy==2.1.3 pillow==10.4.0 pytest==8.4.1 pytest-json-ctrf==0.3.5 litellm==1.74.9
COPY data /workspace/data
COPY skills /root/.claude/skills
COPY skills /root/.codex/skills
COPY skills /root/.opencode/skill
COPY skills /root/.goose/skills
COPY skills /root/.factory/skills
COPY skills /root/.agents/skills
COPY skills /root/.github/skills
COPY skills /root/.gemini/skills
ENV GEMINI_CLI_TRUST_WORKSPACE=true
