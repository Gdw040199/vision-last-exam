"""Continuous outer relaxation. All eliminations conditional on measured point boxes."""
import json, numpy as np, sys
from itertools import product, permutations
from scipy.optimize import linprog
from scipy.linalg import block_diag

p = json.load(open("environment/assets/cameras.json"))
A = np.double(p["A"]) * [1, 1, 1, 1000] / 1e6
B = np.double(p["B_axes"]) / 1e6
ca = -np.linalg.solve(A[:, :3], A[:, 3])
c = np.double(p["B_rough_mm"])

z = json.load(open("authoring/pixels.json"))
a, b = map(np.array, (z["A"], z["B"]))
D = c - ca
bounds = list(zip(D - 50, D + 50))
# camera baseline direction support and lower secant
dirs = np.array(list(product([-1, 0, 1], repeat=3)))
dirs = dirs[np.any(dirs, axis=1)]
dirs = dirs / np.linalg.norm(dirs, axis=1, keepdims=True)
Ui = np.zeros((0, 3))
Vi = np.empty(0)
m = np.eye(4)
W = np.vstack(
    [np.kron(m[i] - m[j], np.eye(3)) for i, j in ((1, 0), (2, 0), (3, 0), (1, 2))]
).reshape(4, 3, 12)
L = np.array([190, 140, np.hypot(190, 140), np.hypot(190, 140)])
supp = np.vstack([dirs @ w for w in W])
H = np.repeat(L + 5, len(dirs))
E = np.hstack([np.eye(3) * v for v in [1, -1, -1, 1]])


def work(U, V, obj):
    size = len(obj)
    k = (size - 3) // 12
    scale = np.maximum(np.max(np.abs(U), axis=1), 1)
    for alg in ["highs-ds", "highs-ipm"]:
        res = linprog(
            obj,
            U / scale[:, None],
            V / scale,
            np.pad(block_diag(*([E] * k)), ((0, 0), (0, 3))),
            np.zeros(3 * k),
            bounds=[(None, None)] * (size - 3) + bounds,
            method=alg,
        )
        if res.status in (0, 2):
            return res
    raise RuntimeError(res.message)


def cones(M, x, e):
    r = M[:2] - x[:, None] * M[2]
    return np.vstack([r - e * M[2], -r - e * M[2], -M[2]])


def pair(x, y, eps):
    eps = np.broadcast_to(eps, (2,))
    # positions measured relative to A centre
    wa = block_diag(*[cones(A[:, :3], u, eps[0]) for u in x])
    wb = block_diag(*[cones(B, v, eps[1]) for v in y])
    U = np.vstack(
        [
            np.pad(wa, ((0, 0), (0, 3))),
            np.hstack([wb, -wb.reshape(-1, 4, 3).sum(1)]),
            np.pad(supp, ((0, 0), (0, 3))),
            np.pad(Ui, ((0, 0), (12, 0))),
        ]
    )
    V = np.r_[np.zeros(40), H, Vi]
    for iteration in range(3):
        extra = []
        h = []
        for w, l in zip(W, L):
            g = np.pad(w, ((0, 0), (0, 3)))
            limits = []
            for row in np.vstack([g, -g]):
                ans = work(U, V, row)
                if ans.status == 2:
                    return
                assert ans.success, ans.message
                limits.append(ans.fun - 1e-5)
            lo, hi = np.array(limits[:3]), -np.array(limits[3:])
            mid = (lo + hi) / 2
            extra.extend([-2 * mid @ g, mid @ g])
            h.extend([-((l - 5) ** 2) - lo @ hi, (l + 5) * np.linalg.norm(mid)])
        U = np.vstack([U, extra])
        V = np.r_[V, h]
    return U, V


def test(group):
    U = np.hstack(
        [
            block_diag(*[v[:, :-3] for v, t in group]),
            np.vstack([v[:, -3:] for v, t in group]),
        ]
    )
    V = np.concatenate([t for u, t in group])
    res = work(U, V, np.zeros(U.shape[1]))
    assert res.status in [0, 2]
    return res.success


def run(e):
    rows = []
    for i, x in enumerate(a):
        row = []
        for j, y in enumerate(b):

            def ray(x, M, eps):
                pts = x[:, None, :] + np.array(list(product([-eps, eps], repeat=2)))
                return (
                    np.concatenate([pts, np.ones_like(pts[:, :, :1])], 2)
                    @ np.linalg.inv(M[:, :3]).T
                )

            if e < 0:
                eps = (
                    7 if (i == 0 or e == -2 and i < 4) else 6,
                    {3: 15, 6: 15, 8: 15, 16: 15, 18: 8}.get(j + 1, 6),
                )
            else:
                eps = (e, e)
            t = np.cross(
                ray(x, A, eps[0])[:, None, :, None], ray(y, B, eps[1])[None, :, None, :]
            )
            d = t @ D
            r = np.abs(t).sum(-1) * 50
            valid = ((d - r).min((2, 3)) <= 0) & ((d + r).max((2, 3)) >= 0)
            for s in permutations(range(4)):
                if not all(valid[l, m] for l, m in enumerate(s)):
                    continue
                h = pair(x, y[list(s)], eps)
                if h is not None and test([h]):
                    row.append((j + 1, h))
        rows.append(row)
        print(i + 1, [k for k, v in row], flush=True)

    def rec(ii, seq, used=(), group=()):
        if len(seq) == 0:
            yield ii, used
            return
        for j, h in rows[seq[0]]:
            if j not in used and (not group or test(group + (h,))):
                yield from rec(ii, seq[1:], used + (j,), group + (h,))

    candidates = set()
    for i, j in permutations(range(3), 2):
        seq = [4 * i + 1, 4 * i + 2, *range(4 * j, 4 * j + 4)]
        candidates.update(rec((i + 1, j + 1), seq))
    print("epsilon", e, "count", len(candidates), "survivors", sorted(candidates)[:10])


if __name__ == "__main__":
    run(float(sys.argv[1]))
