from math import sqrt, ceil
from scipy.stats import norm
def n_per_group(p1,p2,alpha=0.05,power=0.80):
    za,zb=norm.ppf(1-alpha/2),norm.ppf(power); pb=(p1+p2)/2
    return (za*sqrt(2*pb*(1-pb))+zb*sqrt(p1*(1-p1)+p2*(1-p2)))**2/(p1-p2)**2
# 题4：基线30%，目标降到24%；全员使用
n_full=n_per_group(0.30,0.24); print('full',n_full,ceil(n_full))
# 七成实际使用：效应稀释到 0.06*0.7=0.042
n_ad=n_per_group(0.30,0.30-0.06*0.7); print('adopt70',n_ad,ceil(n_ad), n_ad/n_full)
# 整群 m=15 工单/班次, rho=0.04
deff=1+(15-1)*0.04; print('deff',deff, ceil(n_ad)*deff, ceil(ceil(n_ad)*deff/15))
# 题6
Cm,Cr,Ch,Cf,Na=520,380,640,210,400
print('c',(Cm+Cr+Ch+Cf)/Na, Cm+Cr+Ch+Cf)
run=Cm+Cr+Ch  # 运行成本(不含固定成本摊销)
print('run',run)
