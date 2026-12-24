import numpy as np, statsmodels.api as sm
from its_fit import fit_its
rng=np.random.default_rng(2026)
n,t0=36,24
t=np.arange(n); post=(t>=t0).astype(float)
def noise(rho):
    e=np.zeros(n)
    for i in range(n): e[i]=(rho*e[i-1] if i else 0)+rng.normal(0,1.5*np.sqrt(1-rho**2))
    return e
def gen(level,slope,rho):
    return 50+0.25*t+3*np.sin(2*np.pi*t/12)+level*post+slope*(t-t0)*post+noise(rho)
def est_correct(y): return fit_its(y,t0)[0].params[2]
def est_wrong(y):
    X=np.column_stack([np.ones(n),t,post,t*post,np.sin(2*np.pi*t/12),np.cos(2*np.pi*t/12)])
    return sm.OLS(y,X).fit().params[2]
def est_noseason(y):
    X=np.column_stack([np.ones(n),t,post,(t-t0)*post]); return sm.OLS(y,X).fit().params[2]
def est_naive(y): return y[t0:].mean()-y[:t0].mean()
N=2000
for name,slope in (('A 无斜率变化',0.0),('B 斜率变化-0.3',-0.3)):
    out={k:[] for k in ('correct','wrong','noseason','naive')}
    for k in range(N):
        y=gen(-5,slope,0.4)
        out['correct'].append(est_correct(y)); out['wrong'].append(est_wrong(y)); out['noseason'].append(est_noseason(y)); out['naive'].append(est_naive(y))
    print(name,{k:(round(np.mean(v),2),round(np.std(v),2)) for k,v in out.items()})
for rho in (0.0,0.4):
    cov=0;ests=[]
    for k in range(N):
        y=gen(-5,0.0,rho); r,_=fit_its(y,t0); ci=r.conf_int()[2]; cov+=ci[0]<=-5<=ci[1]
    print('rho',rho,'OLS coverage',cov/N)
# 追加：rho=0.4时，几种标准误处理的覆盖率
cov={'OLS':0,'HAC3':0,'GLSAR1':0}
for k in range(N):
    y=gen(-5,0.0,0.4)
    X=np.column_stack([np.ones(n),t,post,(t-t0)*post,np.sin(2*np.pi*t/12),np.cos(2*np.pi*t/12)])
    ci=sm.OLS(y,X).fit().conf_int()[2]; cov['OLS']+=ci[0]<=-5<=ci[1]
    ci=sm.OLS(y,X).fit(cov_type='HAC',cov_kwds={'maxlags':3}).conf_int()[2]; cov['HAC3']+=ci[0]<=-5<=ci[1]
    ci=sm.GLSAR(y,X,rho=1).iterative_fit(maxiter=10).conf_int()[2]; cov['GLSAR1']+=ci[0]<=-5<=ci[1]
print('rho0.4 coverage',{k:v/N for k,v in cov.items()})
