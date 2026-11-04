# Held-out seal commitments

One public record per sealed held-out version, written by `python -m synthetic.heldout seal --publish` and committed by the story owner. A record carries versions, the toolchain fingerprint, plan counts, the algorithm, and an HMAC commitment. It reveals no seed, seed digest, private path, file digest, value, or label. See `synthetic/README.md` ("Held-out sealing").
