"""Input-only predictors followed by comparison against held-out motion capture."""
from pathlib import Path
import sys, time, math

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "solution"))
import solve as S
from check import *
import features as F


def complete(pred):
    ix = np.array(sorted(pred))
    tt = ts[frames].clip(ts[ix[0]], ts[ix[-1]])
    rr = Slerp(ts[ix], Rotation.from_matrix(np.array([pred[i][0] for i in ix])))(
        tt
    ).as_matrix()
    xx = np.stack(
        [np.interp(tt, ts[ix], u) for u in np.array([pred[i][1] for i in ix]).T], 1
    )
    return {i: (r, x) for i, r, x in zip(frames, rr, xx)}


def assess(label, links):
    ans, ties = S.optimize(links, n)
    gtlinks = [tuple(sorted(x)) for x in meas["contact"]]
    correct = sum(a == b for a, b in zip(links, gtlinks))
    if ans:
        match = sum(x == y for x, y in zip(truth["counts"], ans["counts"]))
        print(
            label,
            correct,
            "/104 links,",
            match,
            "/44 counts, pair",
            ans["pair"],
            "loss",
            len(ans["missing"]),
            "ties",
            ties,
            "score",
            int(ans == truth),
            flush=True,
        )
    else:
        print(label, correct, "/104 links. No eligible pair, score 0", flush=True)
    print(
        "wrong link IDs",
        [j for j, (a, b) in enumerate(zip(links, gtlinks), 1) if a != b][:14],
        flush=True,
    )


def report(name, pred):
    print("Poses localized directly", len(set(pred) & set(frames)))
    pred = complete(pred)
    assess(name, S.links(log, pred))


def run():
    info, images, refs = S.inputs(root / "environment/assets")
    K, D = np.array(info["K"]), np.array(info["D"])
    static = {i: (r, c) for i, r, c, d in refs}
    nearest = {i: static[min(static, key=lambda j: abs(ts[i] - ts[j]))] for i in frames}
    report("Nearest survey", nearest)
    report("Interpolate survey poses", static)
    rr, xx = poses(ts[frames])
    report(
        "True center but fixed survey orientation",
        {i: (refs[0][1], c) for i, c in zip(frames, xx)},
    )
    # An intentionally privileged control. Keep the measured positions, but flatten the geometry.
    yz = np.array([a @ b.T + c for a, b, c in zip(tips, rr, xx)])[:, :, :2]
    flat = np.linalg.norm(yz[:, :, None] - caches[None, None, :, :2], axis=-1).argmin(
        -1
    )
    assess(
        "True tip positions flattened to XY",
        list(map(tuple, np.sort(flat, axis=-1).tolist())),
    )
    for kind in ["sift", "orb"]:
        ref = F.prepare(images, refs, kind, K, D)
        pred = {}
        for i in frames:
            z = F.findpose(images[i], int(i), ref, kind, K, D, m=4)
            if z is not None:
                pred[i] = z
        report(kind + " and PnP, interpolate missing", pred)
    t0 = time.monotonic()
    est = S.estimate_flow(images, refs, frames, K, D)
    print("Flow and PnP seconds", round(time.monotonic() - t0, 2))
    report("Forward/backward LK + PnP", est)
    assert S.optimize(S.links(log, est), n) == (truth, 1)
    loc = np.stack([tips[j] @ est[i][0].T + est[i][1] for j, i in enumerate(frames)])
    pos = np.stack([tips[j] @ rr[j].T + xx[j] for j, i in enumerate(frames)])
    print(
        "Tip error in meters p50 p90 max",
        np.percentile(np.linalg.norm(loc - pos, axis=2), [50, 90, 100]),
    )
    print(
        "Inlier range",
        min(val[2] for val in est.values()),
        max(val[2] for val in est.values()),
    )
    # Keep poses at every fourth pulse and interpolate within the log.
    report("One in four recovered poses", {i: est[i] for i in frames[::4]})
    # Graph-only shortcuts use the true edges.
    true = [tuple(sorted(x)) for x in meas["contact"]]
    rev = S.replay(list(reversed(true)), n)
    print(
        "Reverse time, correct totals",
        sum(u == v.bit_count() for u, v in zip(truth["counts"], rev)),
    )
    conn = S.replay(true * n, n)
    print(
        "Static transitive closure, correct totals",
        sum(u == v.bit_count() for u, v in zip(truth["counts"], conn)),
    )


if __name__ == "__main__":
    run()
