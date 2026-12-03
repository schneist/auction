# Container with ase + this repository, for bidders (bin/bid, default) and auctioneers
# (entrypoint override: ase plan/run with ase/round.flow.json).
# The bidder's own files stay in a mounted folder:
#   docker build -t auction-bidder .
#   docker run --rm -it -e ANTHROPIC_API_KEY -v "$PWD/auctions:/work/auctions" auction-bidder lanes-2027-q1 acme
# Supplier GUI (then open http://127.0.0.1:8765/; any host port works):
#   docker run --rm -e ANTHROPIC_API_KEY -v "$PWD/auctions:/work/auctions" -p 127.0.0.1:8765:8765 \
#     --entrypoint python3 auction-bidder gui/server.py --bind 0.0.0.0
# Auctioneer GUI: the same with gui/server.py --role auctioneer --bind 0.0.0.0
FROM eclipse-temurin:21-jdk

ARG SBT_VERSION=1.10.7
# ase commit this image is built against (pinned, like ase/ase-fassung.txt in ducktest)
ARG ASE_COMMIT=76dd071

RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 git bubblewrap curl ca-certificates \
 && rm -rf /var/lib/apt/lists/* \
 && curl -fsSL "https://github.com/sbt/sbt/releases/download/v${SBT_VERSION}/sbt-${SBT_VERSION}.tgz" | tar xz -C /opt \
 && ln -s /opt/sbt/bin/sbt /usr/local/bin/sbt

RUN git clone https://github.com/schneist/agentic-step-engine /opt/ase \
 && git -C /opt/ase checkout --detach "${ASE_COMMIT}" \
 && (/opt/ase/bin/ase --version || true) \
 && test -s /opt/ase/target/ase-classpath.txt

WORKDIR /work
COPY requirements.txt .
RUN apt-get update && apt-get install -y --no-install-recommends python3-pip \
 && rm -rf /var/lib/apt/lists/* \
 && pip3 install --break-system-packages -r requirements.txt
COPY auction ./auction
COPY bin ./bin
COPY docs ./docs
COPY ase ./ase
COPY gui ./gui
EXPOSE 8765
ENV ASE=/opt/ase/bin/ase
ENTRYPOINT ["bin/bid"]
