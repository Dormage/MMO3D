# Holds the bot program and nothing else: no server code, no shell, no keys.
# `run.sh` builds the static program first.
FROM scratch
COPY target/x86_64-unknown-linux-gnu/release/bots /bots
ENTRYPOINT ["/bots"]
