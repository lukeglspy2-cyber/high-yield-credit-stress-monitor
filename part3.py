"""Luke Gillespie Credit Stress Index v1.0: descriptive, prior-only composite. See PART3_README.md."""
from pathlib import Path
import argparse
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from part2 import load_inputs
from macro_charts import PALETTE, INK, MUTED

ROOT = Path(__file__).resolve().parent
VERSION = '1.0'
WINDOW = 252
LOOKBACK = 20
# Weights are research assumptions, fixed before validation; each pillar has equal-weight inputs.
PILLARS = {
    'Aggregate spreads': (0.25, ['HY_OAS']),
    'Credit quality divergence': (0.25, ['CCC_minus_BB', 'B_minus_BB']),
    'Spread widening momentum': (0.20, ['HY_change20', 'CCC_BB_change20']),
    'Credit ETF weakness': (0.15, ['HYG_IEI_weakness20']),
    'Broader financial stress': (0.15, ['VIX', 'Baa_Treasury_proxy']),
}
LABELS = ['Low', 'Subdued', 'Normal', 'Elevated', 'High']
BINS = [0,20,40,60,80,100]
SOURCE = 'ICE BofA, Moody’s, Fed, CBOE via FRED; Yahoo Finance'

def prepare(d,e):
    idx=e['SPY_Adj_Close'].dropna().index
    idx=idx[idx.day_of_week<5]
    f=d.reindex(idx)[['HY_OAS','BB_OAS','B_OAS','CCC_OAS','VIX','Baa_Treasury_proxy']].copy()
    for t in ['HYG','IEI','SPY']: f[t]=e[f'{t}_Adj_Close'].reindex(idx)
    f['CCC_minus_BB']=f.CCC_OAS-f.BB_OAS
    f['B_minus_BB']=f.B_OAS-f.BB_OAS
    f['HY_change20']=f.HY_OAS-f.HY_OAS.shift(LOOKBACK)
    f['CCC_BB_change20']=f.CCC_minus_BB-f.CCC_minus_BB.shift(LOOKBACK)
    f['HYG_IEI_weakness20']=100*(f.IEI/f.IEI.shift(LOOKBACK)-f.HYG/f.HYG.shift(LOOKBACK))
    return f

def prior_percentile(s, window=WINDOW):
    """Midrank of current value vs strictly prior valid observations; no filling."""
    v=s.dropna()
    return v.rolling(window+1,min_periods=window+1).apply(
        lambda a: 100*((a[:-1]<a[-1]).sum()+0.5*(a[:-1]==a[-1]).sum())/window, raw=True
    ).reindex(s.index)

def classify(s):
    # Exact threshold boundaries: 20 belongs to Subdued, etc.; 100 remains High.
    return pd.cut(s,[-np.inf,20,40,60,80,np.inf],labels=LABELS,right=False).where(s.notna())

def compute(f, window=WINDOW):
    features=list(dict.fromkeys(c for _,cols in PILLARS.values() for c in cols))
    scores=pd.DataFrame({c:prior_percentile(f[c],window) for c in features},index=f.index)
    pillars=pd.DataFrame({p:scores[cols].mean(axis=1,skipna=False) for p,(_,cols) in PILLARS.items()},index=f.index)
    weights=pd.Series({p:w for p,(w,_) in PILLARS.items()})
    contributions=pillars.mul(weights,axis=1)
    result=pd.DataFrame(index=f.index)
    result['LGCSI']=contributions.sum(axis=1,min_count=len(weights))
    # Level excludes explicit spread momentum and ETF-return pillars, both of which are change metrics.
    level=['Aggregate spreads','Credit quality divergence','Broader financial stress']
    result['stress_level']=contributions[level].sum(axis=1,min_count=len(level))/weights[level].sum()
    result['stress_momentum']=pillars['Spread widening momentum']
    result['regime']=classify(result.LGCSI)
    result['components_available']=scores.notna().sum(axis=1)
    for h in (1,5,20): result[f'change_{h}']=result.LGCSI-result.LGCSI.shift(h)
    return result,scores,pillars,contributions

def latest_snapshot(f,result,scores,pillars,contributions,window=WINDOW):
    valid=result.LGCSI.dropna()
    if valid.empty: raise ValueError('No fully scored sessions. Need at least 252 prior valid observations per input plus 20-session momentum warm-up.')
    t=valid.index[-1]; latest=f.index[-1]; lag=len(f.index)-1-f.index.get_loc(t)
    rows=[]
    for p,(w,cols) in PILLARS.items():
        for c in cols:
            last=f[c].last_valid_index()
            rows.append(dict(pillar=p,component=c,component_weight=w/len(cols),value=f.at[t,c],percentile=scores.at[t,c],contribution=w/len(cols)*scores.at[t,c],score_date=t,latest_input_date=last))
    summary=dict(version=VERSION,score_date=str(t.date()),latest_observed_spy_date=str(latest.date()),session_lag=int(lag),score=float(valid.iloc[-1]),regime=str(result.at[t,'regime']),stress_level=float(result.at[t,'stress_level']),stress_momentum=float(result.at[t,'stress_momentum']),first_score_date=str(valid.index[0].date()),scored_sessions=len(valid),window=window)
    for h in (1,5,20):
        value=result.at[t,f'change_{h}']; summary[f'change_{h}']=float(value) if pd.notna(value) else None
    return summary,pd.DataFrame(rows)

def forward_study(f,result):
    rows=[]
    for delay in (1,2):
        for h in (5,20,60):
            outcomes={'HY OAS (bp)':f.HY_OAS.shift(-delay-h)-f.HY_OAS.shift(-delay),
                      'HYG (%)':100*(f.HYG.shift(-delay-h)/f.HYG.shift(-delay)-1),
                      'SPY (%)':100*(f.SPY.shift(-delay-h)/f.SPY.shift(-delay)-1)}
            for target,y in outcomes.items():
                a=pd.concat([result.LGCSI.rename('score'),result.regime.rename('regime'),y.rename('outcome')],axis=1).dropna()
                for group in ['All eligible']+LABELS:
                    b=a if group=='All eligible' else a[a.regime==group]
                    for nonoverlap in (False,True):
                        v=b
                        if nonoverlap:
                            positions=f.index.get_indexer(b.index); keep=[]; last=-h
                            for j,pos in enumerate(positions):
                                if pos-last>=h: keep.append(j); last=pos
                            v=b.iloc[keep]
                        x=v.outcome
                        rows.append(dict(delay=delay,horizon=h,target=target,regime=group,nonoverlap=nonoverlap,n=len(x),mean=x.mean(),median=x.median(),positive_pct=100*(x>0).mean() if len(x) else np.nan))
    return pd.DataFrame(rows)

def canvas(title,subtitle,ylabel):
    fig,ax=plt.subplots(figsize=(11,5.6),facecolor='white'); fig.subplots_adjust(left=.14,right=.96,top=.78,bottom=.24)
    for side in ['top','right','left']: ax.spines[side].set_visible(False)
    ax.spines['bottom'].set_color('#D3DAE0'); ax.grid(axis='y',color='#DDE3E8',lw=.8); ax.set_axisbelow(True)
    ax.tick_params(colors=MUTED,length=0); ax.set_ylabel(ylabel,color=MUTED)
    fig.text(.10,.93,title,fontsize=21,weight='bold',color=INK)
    fig.text(.10,.865,subtitle,fontsize=10,color=MUTED)
    fig.text(.10,.045,f'Data: {SOURCE} | Research and analysis: Luke Gillespie',fontsize=9,color=MUTED)
    return fig,ax

def save(fig,out,name,show):
    for ext in ('png','svg'): fig.savefig(out/f'{name}.{ext}',dpi=300,bbox_inches='tight',facecolor='white')
    if show: plt.show()
    plt.close(fig)

def time_axis(ax,idx):
    loc=mdates.AutoDateLocator(minticks=4,maxticks=8); ax.xaxis.set_major_locator(loc); ax.xaxis.set_major_formatter(mdates.ConciseDateFormatter(loc)); ax.set_xlim(idx[0],idx[-1] if len(idx)>1 else idx[0]+pd.Timedelta(days=1))

def charts(f,r,p,c,summary,fw,out,show):
    valid=r.LGCSI.dropna(); t=valid.index[-1]; start=valid.index[0]; idx=r.loc[start:].index
    fig,ax=canvas('Luke Gillespie Credit Stress Index','Version 1.0 | weighted trailing percentiles | 0–100, not a crisis probability','Stress score')
    for low,high,color in zip(BINS[:-1],BINS[1:],['#168578','#168578','#C58A38','#C94D4D','#C94D4D']):
        ax.axhspan(low,high,color=color,alpha=.05 if low in (20,40,60) else .12)
    for y in BINS[1:-1]: ax.axhline(y,color=MUTED,lw=.6,ls='--')
    ax.plot(idx,r.loc[start:,'LGCSI'],color=PALETTE[0],lw=1.8); ax.scatter([t],[valid.iloc[-1]],color=PALETTE[0],zorder=5)
    ax.annotate(f'{valid.iloc[-1]:.1f} | {summary["regime"]}',(t,valid.iloc[-1]),xytext=(-8,10),textcoords='offset points',ha='right',color=INK,weight='bold'); ax.set_ylim(0,105); time_axis(ax,idx); save(fig,out,'lgcsi_history',show)
    fig,ax=canvas('Credit stress | level vs. momentum','Level excludes change-based pillars; momentum = spread widening percentile blend','Score (0–100)')
    for col,label,color in [('stress_level','Stress level',PALETTE[1]),('stress_momentum','Spread widening momentum',PALETTE[2]),('LGCSI','Composite',PALETTE[0])]: ax.plot(idx,r.loc[start:,col],label=label,color=color,lw=1.5)
    ax.axhline(50,color=MUTED,ls='--',lw=.8); ax.set_ylim(0,100); time_axis(ax,idx); ax.legend(loc='upper left',bbox_to_anchor=(0,-.14),ncol=3,frameon=False); save(fig,out,'level_vs_momentum',show)
    fig,ax=canvas('LGCSI | latest pillar scores',f'{t.date()} | 0–100 percentile blends | weights shown','')
    names=list(PILLARS); vals=p.loc[t,names]; y=np.arange(len(names)); bars=ax.barh(y,vals,color=PALETTE[:5]); ax.set_yticks(y,[f'{n} ({PILLARS[n][0]:.0%})' for n in names]); ax.invert_yaxis(); ax.set_xlim(0,110); ax.set_xlabel('Pillar score'); ax.grid(axis='y',visible=False); ax.grid(axis='x',color='#DDE3E8');
    for bar,v in zip(bars,vals): ax.text(v+1,bar.get_y()+bar.get_height()/2,f'{v:.1f}',va='center',color=INK)
    fig.subplots_adjust(left=.32); save(fig,out,'latest_pillars',show)
    fig,ax=canvas('LGCSI | component contributions',f'{t.date()} | weighted points sum to {valid.iloc[-1]:.1f} out of 100','')
    vals=c.loc[t,names]; bars=ax.barh(y,vals,color=PALETTE[:5]); ax.set_yticks(y,names); ax.invert_yaxis(); ax.set_xlim(0,30); ax.set_xlabel('Contribution (index points)'); ax.grid(axis='y',visible=False); ax.grid(axis='x',color='#DDE3E8');
    for bar,v in zip(bars,vals): ax.text(v+.3,bar.get_y()+bar.get_height()/2,f'{v:.1f}',va='center',color=INK)
    fig.subplots_adjust(left=.29); save(fig,out,'latest_contributions',show)
    fig,ax=canvas('LGCSI | historical pillar scores','Five fixed-weight pillars | missing observations remain missing','Score (0–100)')
    for i,name in enumerate(names): ax.plot(idx,p.loc[start:,name],label=name,color=PALETTE[i],lw=1.3)
    ax.set_ylim(0,100); time_axis(ax,idx); ax.legend(loc='upper left',bbox_to_anchor=(0,-.14),ncol=2,frameon=False,fontsize=9); save(fig,out,'pillar_history',show)
    fig,ax=canvas('LGCSI | stress vs. HY spreads','Same-date observations | separate axes | descriptive, not a forecast','LGCSI (0–100)')
    ax.plot(idx,r.loc[start:,'LGCSI'],color=PALETTE[1],label='LGCSI'); ax.set_ylim(0,100); ax2=ax.twinx(); ax2.plot(idx,f.loc[start:,'HY_OAS'],color=PALETTE[3],label='HY OAS'); ax2.set_ylabel('HY OAS (bp)',color=PALETTE[3]); ax2.tick_params(axis='y',colors=PALETTE[3]); ax2.spines['top'].set_visible(False); ax2.spines['left'].set_visible(False); time_axis(ax,idx); fig.subplots_adjust(right=.88); ax.legend(loc='upper left',bbox_to_anchor=(0,-.14),frameon=False); ax2.legend(loc='upper right',bbox_to_anchor=(1,-.14),frameon=False); save(fig,out,'index_vs_hy',show)
    for target,name,unit in [('HY OAS (bp)','forward_hy','Forward spread change (bp)'),('HYG (%)','forward_hyg','Forward adjusted return (%)')]:
        fig,ax=canvas(f'After LGCSI stress | {target}','20-session outcomes | 1-session assumed delay | overlapping; n < 10 omitted',unit)
        b=fw[(fw.delay==1)&(fw.horizon==20)&(fw.target==target)&(~fw.nonoverlap)].set_index('regime').reindex(['All eligible']+LABELS); vals=b['mean'].where(b.n>=10); bars=ax.bar(np.arange(len(b)),vals,color=[PALETTE[3]]+PALETTE[:5]); ax.set_xticks(np.arange(len(b)),b.index); ax.axhline(0,color=MUTED,lw=.8); ax.margins(y=.3)
        for rect,v,n in zip(bars,vals,b.n):
            if pd.notna(v): ax.annotate(f'n={int(n)}',(rect.get_x()+rect.get_width()/2,v),xytext=(0,5 if v>=0 else -5),textcoords='offset points',ha='center',va='bottom' if v>=0 else 'top',fontsize=8)
        if vals.isna().all(): ax.text(.5,.5,'Insufficient observations',transform=ax.transAxes,ha='center')
        save(fig,out,name,show)

def main(data_dir=None,out_dir=None,show=True):
    folder=Path(data_dir) if data_dir else ROOT/'data'/'processed'; out=Path(out_dir) if out_dir else ROOT/'outputs'/'part3'
    d,e,audit=load_inputs(folder); f=prepare(d,e); r,s,p,c=compute(f); summary,detail=latest_snapshot(f,r,s,p,c); fw=forward_study(f,r)
    out.mkdir(parents=True,exist_ok=True)
    history=pd.concat([r,p.add_prefix('pillar__'),c.add_prefix('contribution__'),s.add_prefix('percentile__')],axis=1)
    history.to_csv(out/'lgcsi_history.csv',index_label='Date'); detail.to_csv(out/'latest_components.csv',index=False); fw.to_csv(out/'forward_outcomes.csv',index=False)
    (out/'latest_score.json').write_text(json.dumps(summary,indent=2,allow_nan=False),encoding='utf-8')
    print('PART 3 — LUKE GILLESPIE CREDIT STRESS INDEX (LGCSI) v'+VERSION); print(json.dumps(summary,indent=2))
    if summary['session_lag']: print('STALE RELATIVE TO SPY INPUT: latest complete score precedes latest observed SPY session. Do not label as current.')
    print('Freshness is relative to input files only; check source publication dates and refresh Part 1 for current data.')
    print('\nPillar breakdown:'); print(pd.DataFrame({'weight':{k:v[0] for k,v in PILLARS.items()},'score':p.loc[pd.Timestamp(summary['score_date'])],'points':c.loc[pd.Timestamp(summary['score_date'])]}).round(2).to_string())
    print('\nComponent breakdown:'); print(detail[['component','value','percentile','contribution']].round(2).to_string(index=False))
    print('\n20-session forward outcomes (overlapping; assumed 1-session publication delay):'); print(fw[(fw.delay==1)&(fw.horizon==20)&(~fw.nonoverlap)][['target','regime','n','mean','positive_pct']].round(2).to_string(index=False))
    with plt.rc_context({'font.family':'DejaVu Sans','font.size':11}): charts(f,r,p,c,summary,fw,out,show)
    print('\nSaved 8 charts (PNG + SVG), 3 CSVs and 1 JSON to:',out)
    print('Descriptive composite; not a calibrated probability, predictive model or trading recommendation. No live data fetch here.')
    return r,s,p,c,summary,detail,fw

if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--data-dir'); parser.add_argument('--out-dir'); parser.add_argument('--no-show',action='store_true'); a=parser.parse_args(); main(a.data_dir,a.out_dir,not a.no_show)
