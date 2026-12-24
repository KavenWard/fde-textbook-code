import numpy as np
rng = np.random.default_rng(2027)
T = 30
t = np.arange(T)
ADOPT = np.array([8, 8, 14, 14, 20, 20])      # 6个分阶段启用的班组，启用月份
THETA = np.array([-0.15, -0.15, -0.05, -0.05, 0.05, 0.05])  # 非随机情形：越早启用的班组，本来越在变好
NCTRL = 2

def tau_const(k): return -3.0
def tau_dyn(k): return -min(0.5 * (k + 1), 5.0)

def make_panel(ordered, tau):
    G = len(ADOPT) + NCTRL
    if ordered:   # 非随机：启用顺序与各组自身趋势相关
        theta = np.concatenate([THETA, np.full(NCTRL, THETA.mean())])
        adopt = np.concatenate([ADOPT, np.full(NCTRL, 10**6)])
    else:         # 随机：启用顺序随机指派
        perm = rng.permutation(len(ADOPT))
        theta = np.concatenate([THETA[perm], np.full(NCTRL, THETA.mean())])
        adopt = np.concatenate([ADOPT, np.full(NCTRL, 10**6)])
    common = -0.1 * t + 3 * np.sin(2 * np.pi * t / 12) - 2.0 * (t >= 12)   # 共同趋势、季节、同期事件
    Y = np.zeros((G, T)); D = np.zeros((G, T)); effect = np.zeros((G, T))
    for g in range(G):
        e = np.zeros(T)
        for i in range(T):
            e[i] = (0.4 * e[i - 1] if i else 0) + rng.normal(0, 1.5 * np.sqrt(1 - 0.16))
        d = (t >= adopt[g]).astype(float)
        eff = np.array([tau(k) if k >= 0 else 0 for k in (t - adopt[g])]) * d
        Y[g] = 50 + rng.normal(0, 3) + theta[g] * t + common + eff + e
        D[g] = d; effect[g] = eff
    return Y, D, effect, adopt

def its_level(y, t0, season=True):
    cols = [np.ones(T), t, (t >= t0).astype(float), (t - t0) * (t >= t0)]
    if season: cols += [np.sin(2*np.pi*t/12), np.cos(2*np.pi*t/12)]
    X = np.column_stack(cols)
    return np.linalg.lstsq(X, y, rcond=None)[0][2]

def twfe(Y, D):
    G = Y.shape[0]
    gi = np.repeat(np.arange(G), T); ti = np.tile(t, G)
    X = np.column_stack([D.ravel()] + [(gi == g).astype(float) for g in range(G)] + [(ti == k).astype(float) for k in range(1, T)])
    return np.linalg.lstsq(X, Y.ravel(), rcond=None)[0][0]

def robust(Y, adopt):
    ctrl = Y[adopt >= 10**6]; ests = []; w = []
    for g in np.where(adopt < 10**6)[0]:
        a = adopt[g]; base = a - 1
        for k in range(a, T):
            att = (Y[g, k] - Y[g, base]) - (ctrl[:, k].mean() - ctrl[:, base].mean())
            ests.append(att)
    return np.mean(ests)

def one(ordered, tau):
    Y, D, eff, adopt = make_panel(ordered, tau)
    tr = np.where(adopt < 10**6)[0]
    truth = eff[D == 1].mean()
    ba = np.mean([Y[g, adopt[g]:].mean() - Y[g, :adopt[g]].mean() for g in tr])
    its = np.mean([its_level(Y[g], adopt[g]) for g in tr])
    ctrl = Y[adopt >= 10**6].mean(axis=0)
    cits = np.mean([its_level(Y[g] - ctrl, adopt[g], season=False) for g in tr])
    return truth, ba, its, cits, twfe(Y, D), robust(Y, adopt)

N = 2000
scen = {'A': (False, tau_const), 'B': (True, tau_const), 'C': (False, tau_dyn)}
names = ['真值', '前后对比', '单组ITS', '带对照ITS', '两向固定效应DiD', '稳健DiD']
for s, (o, f) in scen.items():
    R = np.array([one(o, f) for _ in range(N)])
    tr = R[:,0]
    print(s, '真值%.2f'%tr.mean(), ' '.join(f"{n}:偏差{(R[:,i]-tr).mean():+.2f},标准差{R[:,i].std():.2f},均方根{np.sqrt(((R[:,i]-tr)**2).mean()):.2f}" for i, n in enumerate(names) if i>0))
