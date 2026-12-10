"""Part 4: exploratory macro regressions and chronological LGCSI validation.
No live downloads; uses Part 1 inputs and unmodified Part 3 methodology.
"""
from pathlib import Path
import argparse
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import statsmodels.api as sm
from part2 import load_inputs
from part3 import prepare, compute, prior_percentile, canvas, save, time_axis
from macro_charts import PALETTE, INK, MUTED

ROOT = Path(__file__).resolve().parent
HORIZONS = (5, 20, 60)
DELAYS = (1, 2)
MIN_TRAIN = 126
REFIT = 5
MODELS = {
    'Historical mean': [],
    'HY OAS only': ['HY_OAS'],
    'LGCSI only': ['LGCSI'],
    'HY OAS + LGCSI': ['HY_OAS','LGCSI'],
    'HY OAS + macro': ['HY_OAS','VIX','Baa_Treasury_proxy','Treasury_5Y','SPY_ret20'],
    'HY OAS + macro + LGCSI': ['HY_OAS','VIX','Baa_Treasury_proxy','Treasury_5Y','SPY_ret20','LGCSI'],
}
TARGETS = {'HY OAS (bp)':'HY_OAS','HYG (%)':'HYG','HYG minus IEI (pp)':'relative','SPY (%)':'SPY'}

def build_frame(d,e):
    f=prepare(d,e)
    f['Treasury_5Y']=d['Treasury_5Y'].reindex(f.index)
    f['SPY_ret20']=100*(f.SPY/f.SPY.shift(20)-1)
    r,*_=compute(f)
    return f.join(r[['LGCSI','stress_level','stress_momentum','regime']])

def outcomes(f,h,delay):
    a,b=delay,delay+h
    def ret(c): return 100*(f[c].shift(-b)/f[c].shift(-a)-1)
    return pd.DataFrame({'HY OAS (bp)':f.HY_OAS.shift(-b)-f.HY_OAS.shift(-a),
                         'HYG (%)':ret('HYG'),'HYG minus IEI (pp)':ret('HYG')-ret('IEI'),
                         'SPY (%)':ret('SPY')},index=f.index)

def design(train,test,cols):
    if not cols: return np.ones((len(train),1)),np.ones((len(test),1))
    x=train[cols].to_numpy(float); z=test[cols].to_numpy(float)
    mu=x.mean(axis=0); sd=x.std(axis=0); sd=np.where(sd>1e-12,sd,1.)
    return np.column_stack([np.ones(len(x)),(x-mu)/sd]),np.column_stack([np.ones(len(z)),(z-mu)/sd])

def walk_forward(f,y,h,delay,min_train=MIN_TRAIN,refit=REFIT):
    """Identical complete-case dates across models; labels must end before forecast date.
    Refit every refit eligible forecast dates, using only matured labels. No fitting on test block.
    """
    cols=list(dict.fromkeys(c for v in MODELS.values() for c in v))
    a=f[cols].join(y.rename('actual')).dropna().copy()
    a['pos']=f.index.get_indexer(a.index)
    rows=[]; next_fit=0; fitted={}; train=None; last_fit=None; counter=0
    for date,row in a.iterrows():
        pos=int(row.pos)
        eligible=a[a.pos+h+delay<pos]
        if len(eligible)<min_train: continue
        if counter>=next_fit:
            train=eligible.copy(); fitted={}
            for name,cs in MODELS.items():
                x,_=design(train,train.iloc[:1],cs)
                fitted[name]=np.linalg.lstsq(x,train.actual.to_numpy(),rcond=None)[0]
            last_fit=date; next_fit=counter+refit
        for name,cs in MODELS.items():
            _,z=design(train,a.loc[[date]],cs)
            rows.append(dict(signal_date=date,entry_date=f.index[pos+delay],exit_date=f.index[pos+delay+h],fit_date=last_fit,
                             last_training_exit=f.index[int(train.pos.iloc[-1])+delay+h],n_train=len(train),
                             model=name,actual=float(row.actual),forecast=float((z@fitted[name])[0]),position=pos))
        rows.append(dict(signal_date=date,entry_date=f.index[pos+delay],exit_date=f.index[pos+delay+h],fit_date=last_fit,
                         last_training_exit=f.index[int(train.pos.iloc[-1])+delay+h],n_train=len(train),model='Zero change',actual=float(row.actual),forecast=0.,position=pos))
        counter+=1
    return pd.DataFrame(rows)

def evaluate(pred,h):
    rows=[]
    for mode in ['All forecasts','Nonoverlapping']:
        if mode=='Nonoverlapping':
            pos=sorted(pred.position.unique()); keep=[]
            for p in pos:
                if not keep or p-keep[-1]>=h: keep.append(p)
            p=pred[pred.position.isin(keep)]
        else: p=pred
        base=p[p.model=='Historical mean']; mse0=np.mean((base.actual-base.forecast)**2)
        oas=p[p.model=='HY OAS only']; mse_oas=np.mean((oas.actual-oas.forecast)**2)
        for model,g in p.groupby('model',sort=False):
            err=g.actual-g.forecast; mse=np.mean(err**2); nonzero=(g.actual!=0)&(g.forecast!=0)
            rows.append(dict(sample=mode,model=model,n=len(g),rmse=np.sqrt(mse),mae=np.abs(err).mean(),
                             oos_r2_vs_mean=1-mse/mse0 if mse0>0 else np.nan,
                             oos_r2_vs_oas=1-mse/mse_oas if mse_oas>0 else np.nan,
                             directional_hit_pct=100*(np.sign(g.actual[nonzero])==np.sign(g.forecast[nonzero])).mean() if nonzero.any() else np.nan,
                             directional_n=int(nonzero.sum()),first_signal=g.signal_date.min(),last_signal=g.signal_date.max()))
    return pd.DataFrame(rows)

def regression(y,x,lags):
    a=pd.concat([y.rename('y'),x],axis=1).dropna()
    if len(a)<max(40,5*(len(x.columns)+1)): return [],None
    if any(a[c].std()<=1e-12 for c in x.columns): return [],None
    design_x=sm.add_constant(a[x.columns],has_constant='add')
    if np.linalg.matrix_rank(design_x.to_numpy())<design_x.shape[1]: return [],None
    fit=sm.OLS(a.y,design_x).fit(cov_type='HAC',cov_kwds={'maxlags':min(lags,len(a)-1)})
    ci=fit.conf_int(); rows=[]
    for c in x.columns:
        rows.append(dict(factor=c,beta=fit.params[c],lower95=ci.loc[c,0],upper95=ci.loc[c,1],p_value=fit.pvalues[c],n=len(a),r2=fit.rsquared,first=a.index[0],last=a.index[-1]))
    return rows,fit

def macro_regressions(f):
    x=pd.DataFrame({'Treasury 5Y +1bp':100*f.Treasury_5Y.diff(), 'SPY +1%':100*(f.SPY/f.SPY.shift(1)-1), 'VIX +1pt':f.VIX.diff()},index=f.index)
    y={'HY OAS (bp)':f.HY_OAS.diff(),'CCC-BB (bp)':f.CCC_minus_BB.diff(),'Baa proxy (bp)':f.Baa_Treasury_proxy.diff(), 'HYG (%)':100*(f.HYG/f.HYG.shift(1)-1)}
    rows=[]
    for target,series in y.items():
        for spec in ['Same session','Lagged one session']:
            factors=x if spec=='Same session' else x.shift(1)
            result,_=regression(series,factors,5)
            for r in result: rows.append(dict(target=target,specification=spec,**r))
    return pd.DataFrame(rows)

def forward_regressions(f):
    rows=[]
    for delay in DELAYS:
        for h in HORIZONS:
            for target,y in outcomes(f,h,delay).items():
                cols=['HY_OAS','LGCSI','VIX','Baa_Treasury_proxy','Treasury_5Y','SPY_ret20']
                # Coefficients for 10 index points, 100bp OAS, 100bp Baa, 1pp Treasury, 1% SPY.
                x=f[cols].copy(); x['HY_OAS']/=100; x['LGCSI']/=10; x['Baa_Treasury_proxy']/=100
                result,_=regression(y,x,h+delay)
                for r in result: rows.append(dict(delay=delay,horizon=h,target=target,**r))
    return pd.DataFrame(rows)

def charts(f,metrics,pred,macro,forward,out,show):
    for target,tag in [('HY OAS (bp)','oas'),('HYG (%)','hyg')]:
        m=metrics[(metrics.target==target)&(metrics.delay==1)&(metrics.horizon==20)&(metrics['sample']=='All forecasts')]
        fig,ax=canvas(f'LGCSI | forward forecast accuracy: {target}','20 sessions | chronological expanding fits | common dates | lower RMSE is better','')
        if not m.empty:
            ax.barh(m.model,m.rmse,color=[PALETTE[2] if 'LGCSI' in n else PALETTE[1] for n in m.model]); ax.invert_yaxis(); ax.set_xlabel('RMSE (bp)' if tag=='oas' else 'RMSE (%)'); fig.subplots_adjust(left=.36); ax.grid(axis='y',visible=False)
            for i,v in enumerate(m.rmse): ax.text(v,i,f' {v:.2f}',va='center',fontsize=9)
            ax.set_xlim(0,max(m.rmse.max()*1.18,.001))
        else: ax.text(.5,.5,'Insufficient matured observations',transform=ax.transAxes,ha='center')
        save(fig,out,f'forecast_rmse_{tag}',show)
        p=pred[(pred.target==target)&(pred.delay==1)&(pred.horizon==20)]
        fig,ax=canvas(f'LGCSI | actual vs. forecast: {target}','20 sessions | forecasts aligned to signal date | overlapping outcomes','bp' if tag=='oas' else '%')
        if not p.empty:
            w=p.pivot(index='signal_date',columns='model',values='forecast'); a=p[p.model=='Historical mean'].set_index('signal_date').actual
            ax.plot(a.index,a,label='Actual forward outcome',color=PALETTE[0],lw=1.3)
            for name,color in [('HY OAS only',PALETTE[3]),('HY OAS + LGCSI',PALETTE[2])]: ax.plot(w.index,w[name],label=name,color=color,lw=1.4)
            ax.axhline(0,color=MUTED,lw=.7); time_axis(ax,w.index); ax.legend(loc='upper left',bbox_to_anchor=(0,-.12),ncol=3,frameon=False,fontsize=9)
        else: ax.text(.5,.5,'Insufficient matured observations',transform=ax.transAxes,ha='center')
        save(fig,out,f'forecast_path_{tag}',show)
    fig,ax=canvas('Credit stress | macro factor sensitivity','Same-session OLS | HY spread change in bp per factor unit | 95% HAC intervals','')
    m=macro[(macro.target=='HY OAS (bp)')&(macro.specification=='Same session')]
    if not m.empty:
        x=m.beta.to_numpy(); ax.barh(m.factor,x,color=PALETTE[1],xerr=np.vstack([x-m.lower95.to_numpy(),m.upper95.to_numpy()-x]),capsize=3); ax.axvline(0,color=MUTED,lw=.8); ax.set_xlabel('HY OAS response (bp)'); fig.subplots_adjust(left=.25); ax.invert_yaxis()
    else: ax.text(.5,.5,'Insufficient observations',transform=ax.transAxes,ha='center')
    save(fig,out,'macro_hy_sensitivity',show)
    fig,ax=canvas('LGCSI | incremental forecast value','20 sessions | MSE improvement vs. matching model without LGCSI | positive is better','Improvement in MSE (%)')
    m=metrics[(metrics.delay==1)&(metrics.horizon==20)&(metrics['sample']=='All forecasts')]
    labels=[]; vals1=[]; vals2=[]
    for target,g in m.groupby('target',sort=False):
        v=g.set_index('model').rmse
        labels.append(target); vals1.append(100*(1-(v['HY OAS + LGCSI']/v['HY OAS only'])**2) if v['HY OAS only']>0 else np.nan); vals2.append(100*(1-(v['HY OAS + macro + LGCSI']/v['HY OAS + macro'])**2) if v['HY OAS + macro']>0 else np.nan)
    if labels:
        x=np.arange(len(labels)); ax.bar(x-.18,vals1,.36,label='OAS baseline',color=PALETTE[1]); ax.bar(x+.18,vals2,.36,label='OAS + macro baseline',color=PALETTE[2]); ax.set_xticks(x,labels,fontsize=9); ax.axhline(0,color=MUTED); ax.legend(loc='upper left',bbox_to_anchor=(0,-.13),ncol=2,frameon=False)
    else: ax.text(.5,.5,'Insufficient forecasts',transform=ax.transAxes,ha='center')
    save(fig,out,'incremental_forecast_value',show)

def main(data_dir=None,out_dir=None,show=True):
    d,e,_=load_inputs(Path(data_dir) if data_dir else ROOT/'data'/'processed'); f=build_frame(d,e)
    out=Path(out_dir) if out_dir else ROOT/'outputs'/'part4'; out.mkdir(parents=True,exist_ok=True)
    if f.LGCSI.dropna().empty: raise ValueError('No complete LGCSI scores; review Parts 1 and 3.')
    macro=macro_regressions(f); forward=forward_regressions(f); preds=[]; scores=[]
    if macro.empty or forward.empty: raise ValueError("Insufficient variation or matched observations for regression diagnostics.")
    for delay in DELAYS:
        for h in HORIZONS:
            for target,y in outcomes(f,h,delay).items():
                p=walk_forward(f,y,h,delay)
                if p.empty: continue
                m=evaluate(p,h); preds.append(p.assign(delay=delay,horizon=h,target=target)); scores.append(m.assign(delay=delay,horizon=h,target=target))
    if not preds: raise ValueError('Insufficient matured labels for chronological tests; need more complete observations.')
    pred=pd.concat(preds,ignore_index=True); metrics=pd.concat(scores,ignore_index=True)
    # Explicitly compare matched controls, not just standalone index performance.
    macro.to_csv(out/'macro_regressions.csv',index=False); forward.to_csv(out/'forward_hac_regressions.csv',index=False); pred.to_csv(out/'walk_forward_predictions.csv',index=False); metrics.to_csv(out/'walk_forward_metrics.csv',index=False)
    print('PART 4 — LGCSI PREDICTIVE VALIDATION AND MACRO FACTORS')
    print(f'Index history: {f.LGCSI.first_valid_index().date()} to {f.LGCSI.last_valid_index().date()} | {f.LGCSI.notna().sum()} scores | v1.0 unchanged')
    print('Training uses only labels ending strictly before forecast date; assumed 1/2-session delay; revised history, not verified vintage data.')
    print('\nSame-session macro associations (not causal):'); print(macro[macro.specification=='Same session'][['target','factor','beta','lower95','upper95','n','r2']].round(3).to_string(index=False))
    print('\n20-session, 1-session-delay chronological results:'); print(metrics[(metrics.delay==1)&(metrics.horizon==20)][['target','sample','model','n','rmse','oos_r2_vs_mean','oos_r2_vs_oas','directional_hit_pct']].round(3).to_string(index=False))
    print('\n20-session incremental MSE reduction from adding LGCSI (%; negative = worse):')
    for target,g in metrics[(metrics.delay==1)&(metrics.horizon==20)&(metrics['sample']=='All forecasts')].groupby('target'):
        v=g.set_index('model').rmse
        def improvement(a,b): return 100*(1-(v[b]/v[a])**2) if v[a]>0 else np.nan
        print(f'{target}: vs OAS {improvement("HY OAS only","HY OAS + LGCSI"):.2f}; vs OAS+macro {improvement("HY OAS + macro","HY OAS + macro + LGCSI"):.2f}')
    with plt.rc_context({'font.family':'DejaVu Sans','font.size':11}): charts(f,metrics,pred,macro,forward,out,show)
    print('\nSaved 6 charts (PNG + SVG) and 4 CSVs:',out)
    print('Exploratory pseudo-out-of-sample evaluation: short sample, overlapping labels, correlated inputs, no verified point-in-time releases or final untouched holdout. No trading signals or live refresh.')
    return macro,forward,metrics,pred

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--data-dir'); p.add_argument('--out-dir'); p.add_argument('--no-show',action='store_true'); a=p.parse_args(); main(a.data_dir,a.out_dir,not a.no_show)
