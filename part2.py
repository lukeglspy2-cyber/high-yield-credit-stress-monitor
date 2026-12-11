"""Part 2: descriptive credit stress research using Part 1's local outputs.
No downloads, synthetic fallback, or fixed end date. See PART2_README.md.
"""
from pathlib import Path
import argparse
import numpy as np
import pandas as pd
from packaging.version import Version
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from macro_charts import PALETTE, INK, MUTED

ROOT = Path(__file__).resolve().parent
HORIZONS = (5, 20, 60)
WINDOWS = (30, 60, 252)
COLORS = dict(zip(['teal','navy','emerald','gold','purple','red'], PALETTE))
SIGNALS = {
    'CCC-BB level': 'CCC_minus_BB', 'CCC-BB widening': 'CCC_BB_change20',
    'B-BB level': 'B_minus_BB', 'HY OAS level': 'HY_OAS',
    'HY OAS widening': 'HY_change20', 'HY-IG level': 'HY_minus_IG',
    'Baa proxy level': 'Baa_Treasury_proxy', 'VIX level': 'VIX',
    'HYG vs IEI weakness': 'HYG_IEI_weakness20',
}
TARGETS = {'HY OAS':'HY_OAS','BB OAS':'BB_OAS','B OAS':'B_OAS',
           'HYG':'HYG','SPY':'SPY','HYG minus IEI':'HYG_IEI','Baa proxy':'Baa_Treasury_proxy'}
REGIMES = [
    ('Dot-com / recession','2000-01-01','2002-12-31'),
    ('GFC','2007-07-01','2009-06-30'),
    ('2011 stress','2011-07-01','2011-12-31'),
    ('2015-16 stress','2015-07-01','2016-03-31'),
    ('COVID shock','2020-02-19','2020-06-30'),
    ('2022 tightening','2022-01-01','2022-12-31'),
    ('April tariffs','2025-04-03','2025-04-30'),
    ('2026 YTD','2026-01-01',None),
]
EVENTS = [('2025-04-02','Tariffs'),('2025-04-09','Pause'),('2026-02-28','War onset'),('2026-09-18','French stress')]
DAILY_REQUIRED = ['HY_OAS','IG_OAS','BB_OAS','B_OAS','CCC_OAS','Baa_Treasury_proxy','VIX','Treasury_5Y']
ETF_REQUIRED = ['HYG','IEI','SPY']


def read_frame(path):
    # pandas 3.1+ uses a unified converter; older versions need explicit round-trip parsing.
    precision = {'float_precision': 'round_trip'} if Version(pd.__version__) < Version('3.1.0') else {}
    f = pd.read_csv(path, index_col='Date', parse_dates=True, **precision)
    if not isinstance(f.index,pd.DatetimeIndex) or f.index.hasnans or f.index.has_duplicates:
        raise ValueError(f'Invalid or duplicate dates in {path}')
    f = f.sort_index().apply(pd.to_numeric, errors='raise')
    if np.isinf(f.to_numpy()).any(): raise ValueError(f'Infinite values in {path}')
    return f


def load_inputs(folder):
    d=read_frame(folder/'fred_daily.csv'); e=read_frame(folder/'etf_prices.csv')
    audit=pd.read_csv(folder/'data_audit.csv')
    for c in DAILY_REQUIRED:
        if c not in d or d[c].dropna().empty: raise ValueError(f'Missing {c}; rerun Part 1')
        if c.endswith('_OAS') and (d[c].dropna()<0).any(): raise ValueError(f'Negative {c}; review units/source')
    for t in ETF_REQUIRED:
        c=f'{t}_Adj_Close'
        if c not in e or e[c].dropna().empty or (e[c].dropna()<=0).any():
            raise ValueError(f'Invalid {c}; rerun Part 1')
    # Check processed file against the most recent Part 1 audit to avoid stale retained files.
    for name,s in [(c,d[c]) for c in DAILY_REQUIRED]+[(t,e[f'{t}_Adj_Close']) for t in ETF_REQUIRED]:
        a=audit.loc[audit['name']==name]
        v=s.dropna()
        if len(a)!=1 or pd.Timestamp(a.iloc[0]['last'])!=v.index[-1] or int(a.iloc[0]['observations'])!=len(v) or not np.isclose(float(a.iloc[0]['latest']),v.iloc[-1]):
            raise ValueError(f'{name}: processed data and audit disagree; rerun Part 1 and review')
        expected='bp' if name.endswith('_OAS') or name=='Baa_Treasury_proxy' else ('USD adjusted close' if name in ETF_REQUIRED else ('percent' if name=='Treasury_5Y' else 'index'))
        if a.iloc[0]['unit']!=expected: raise ValueError(f'{name}: expected {expected}')
    return d,e,audit


def prepare(d,e):
    # Observed SPY trading dates anchor horizons; a missing credit quote stays missing.
    idx=e['SPY_Adj_Close'].dropna().index
    idx=idx[idx.day_of_week<5]
    if len(idx)<253: raise ValueError('Insufficient SPY session history')
    f=d.reindex(idx)[DAILY_REQUIRED].copy()
    for t in ETF_REQUIRED: f[t]=e[f'{t}_Adj_Close'].reindex(idx)
    f['CCC_minus_BB']=f.CCC_OAS-f.BB_OAS
    f['B_minus_BB']=f.B_OAS-f.BB_OAS
    f['HY_minus_IG']=f.HY_OAS-f.IG_OAS
    f['CCC_BB_change20']=f.CCC_minus_BB-f.CCC_minus_BB.shift(20)
    f['HY_change20']=f.HY_OAS-f.HY_OAS.shift(20)
    f['HYG_IEI_weakness20']=100*(f.IEI/f.IEI.shift(20)-f.HYG/f.HYG.shift(20))
    return f


def prior_stats(s,w):
    # Prior w valid observations (not calendar days); missing current observations remain missing.
    v=s.dropna(); hist=v.shift(1); roll=hist.rolling(w,min_periods=w)
    mean=roll.mean(); sd=roll.std(ddof=1)
    z=(v-mean)/sd.where(sd>0)
    pct=v.rolling(w+1,min_periods=w+1).apply(lambda a: 100*((a[:-1]<a[-1]).sum()+.5*(a[:-1]==a[-1]).sum())/w,raw=True)
    return pd.DataFrame({'mean':mean,'sd':sd,'z':z,'percentile':pct}).reindex(s.index)


def features(f):
    out=pd.DataFrame(index=f.index)
    for name,col in SIGNALS.items():
        out[f'{col}__value']=f[col]
        for w in WINDOWS:
            stats=prior_stats(f[col],w)
            for k in ('z','percentile'): out[f'{col}__{k}{w}']=stats[k]
    return out


def forward_targets(f,delay=1):
    # Signal observed on t; return starts at close t+delay. OAS release lags are unverified.
    out=pd.DataFrame(index=f.index)
    for h in HORIZONS:
        for label,col in TARGETS.items():
            if col=='HYG_IEI':
                value=100*(f.HYG.shift(-delay-h)/f.HYG.shift(-delay)-f.IEI.shift(-delay-h)/f.IEI.shift(-delay))
            elif col in ('HYG','SPY'):
                value=100*(f[col].shift(-delay-h)/f[col].shift(-delay)-1)
            else: value=f[col].shift(-delay-h)-f[col].shift(-delay)
            out[f'{col}__fwd{h}']=value
    return out


def lead_lag(f):
    # Correlate trailing five-session changes in X with trailing five-session changes
    # in Y ending k sessions later. k>0: X leads; |k|>=5: no shared time interval.
    rows=[]
    for xname,xcol in [('CCC-BB','CCC_minus_BB'),('B-BB','B_minus_BB'),('CCC OAS','CCC_OAS'),('VIX','VIX'),('HY OAS','HY_OAS')]:
        x=f[xcol]-f[xcol].shift(5)
        for yname,ycol in [('HY OAS','HY_OAS'),('BB OAS','BB_OAS'),('B OAS','B_OAS'),('HYG','HYG'),('SPY','SPY')]:
            y=100*(f[ycol]/f[ycol].shift(5)-1) if ycol in ('HYG','SPY') else f[ycol]-f[ycol].shift(5)
            for lag in (-20,-10,-5,0,5,10,20,60):
                a=pd.concat([x.rename('x'),y.shift(-lag).rename('y')],axis=1).dropna()
                rows.append(dict(signal=xname,target=yname,lag=lag,n=len(a),pearson=a.x.corr(a.y) if len(a)>=30 else np.nan))
    return pd.DataFrame(rows)


def summarize(s,y,h,delay,nonoverlap=False):
    a=pd.concat([s.rename('z'),y.rename('outcome')],axis=1).dropna()
    rows=[]
    for label,mask in [('All eligible',a.z.notna()),('Elevated (z >= 1)',a.z>=1),('Neutral (-1 < z < 1)',a.z.abs()<1),('Subdued (z <= -1)',a.z<=-1)]:
        b=a.loc[mask]
        if nonoverlap:
            # Greedy earliest eligible observation; no overlapping outcome intervals within group.
            pos=s.index.get_indexer(b.index); keep=[]; last=-h
            for i,p in enumerate(pos):
                if p-last>=h: keep.append(i); last=p
            b=b.iloc[keep]
        v=b.outcome
        rows.append(dict(group=label,n=len(v),mean=v.mean(),median=v.median(),positive_pct=100*(v>0).mean() if len(v) else np.nan,first_signal=b.index.min(),last_signal=b.index.max()))
    return rows


def forward_study(z, f):
    rows=[]
    for delay in (1,2):
        y=forward_targets(f,delay)
        for signal,col in SIGNALS.items():
            s=z[f'{col}__z252']
            for target,tcol in TARGETS.items():
                # Keep long-run proxy analysis distinct from actual HY OAS sample.
                for h in HORIZONS:
                    for sample in ('All eligible dates','Common OAS-era dates'):
                        ss=s if sample=='All eligible dates' else s.where(f.HY_OAS.notna() & f.CCC_minus_BB.notna())
                        for nonoverlap in (False,True):
                            for r in summarize(ss,y[f'{tcol}__fwd{h}'],h,delay,nonoverlap):
                                rows.append(dict(signal=signal,target=target,horizon=h,delay=delay,sample=sample,nonoverlap=nonoverlap,**r))
    return pd.DataFrame(rows)


def conditional_study(z,f):
    # Compare CCC-BB elevation with/without broad HY elevation, same available dates.
    rows=[]; outcomes=forward_targets(f,1)
    for signal,col in [('CCC-BB level','CCC_minus_BB'),('CCC-BB widening','CCC_BB_change20')]:
        for target,tcol in [('HY OAS','HY_OAS'),('BB OAS','BB_OAS'),('HYG','HYG'),('SPY','SPY')]:
            for h in HORIZONS:
                a=pd.concat([z[f'{col}__z252'].rename('ccc'),z['HY_OAS__z252'].rename('hy'),outcomes[f'{tcol}__fwd{h}'].rename('y')],axis=1).dropna()
                for broad in (False,True):
                    for weak in (False,True):
                        b=a.loc[((a.hy>=1)==broad)&((a.ccc>=1)==weak),'y']
                        rows.append(dict(signal=signal,target=target,horizon=h,HY_elevated=broad,CCC_BB_elevated=weak,n=len(b),mean=b.mean(),median=b.median(),positive_pct=100*(b>0).mean() if len(b) else np.nan))
    return pd.DataFrame(rows)


def regimes(f):
    rows=[]
    for name,start,end in REGIMES:
        b=f.loc[start:end]
        for col in ('Baa_Treasury_proxy','HY_OAS','CCC_minus_BB','VIX','HYG','SPY'):
            v=b[col].dropna(); n=len(v)
            row=dict(regime=name,requested_start=start,requested_end=end or f.index[-1].date(),series=col,n=n,first=v.index.min(),last=v.index.max(),start_value=v.iloc[0] if n else np.nan,end_value=v.iloc[-1] if n else np.nan,peak=v.max(),trough=v.min())
            row['change_bp']=v.iloc[-1]-v.iloc[0] if n>=2 and col in ('Baa_Treasury_proxy','HY_OAS','CCC_minus_BB') else np.nan
            row['return_pct']=100*(v.iloc[-1]/v.iloc[0]-1) if n>=2 and col in ('HYG','SPY') else np.nan
            row['max_drawdown_pct']=100*(v/v.cummax()-1).min() if n>=2 and col in ('HYG','SPY') else np.nan
            rows.append(row)
    return pd.DataFrame(rows)


def current_snapshot(f,z):
    rows=[]
    for signal,col in SIGNALS.items():
        v=f[col].dropna()
        if v.empty: continue
        t=v.index[-1]; row=dict(signal=signal,as_of=t,session_lag=len(f.index)-1-f.index.get_loc(t),value=v.iloc[-1])
        for w in WINDOWS:
            for k in ('z','percentile'): row[f'{k}{w}']=z.at[t,f'{col}__{k}{w}']
        rows.append(row)
    return pd.DataFrame(rows)


def canvas(title,sub,ylabel,source):
    fig,ax=plt.subplots(figsize=(11,5.6),facecolor='white'); fig.subplots_adjust(left=.12,right=.96,top=.79,bottom=.24)
    for side in ('top','right','left'): ax.spines[side].set_visible(False)
    ax.spines['bottom'].set_color('#D3DAE0'); ax.grid(axis='y',color='#DDE3E8',lw=.8); ax.set_axisbelow(True)
    ax.tick_params(colors=MUTED,length=0); ax.set_ylabel(ylabel,color=MUTED)
    fig.text(.12,.93,title,fontsize=21,weight='bold',color=INK)
    fig.text(.12,.86,sub,fontsize=10,color=MUTED)
    fig.text(.12,.045,f'Data: {source} | Research and analysis: Luke Gillespie',fontsize=9,color=MUTED)
    return fig,ax


def save(fig,out,name,show):
    for ext in ('png','svg'): fig.savefig(out/f'{name}.{ext}',dpi=300,bbox_inches='tight',facecolor='white')
    if show: plt.show()
    plt.close(fig)


def dates(ax,idx,events=True):
    loc=mdates.AutoDateLocator(minticks=4,maxticks=8); ax.xaxis.set_major_locator(loc); ax.xaxis.set_major_formatter(mdates.ConciseDateFormatter(loc))
    if events:
        for i,(date,label) in enumerate(EVENTS):
            t=pd.Timestamp(date)
            if idx.min()<=t<=idx.max():
                ax.axvline(t,color=COLORS['red'],ls=':',lw=1,alpha=.8)
                ax.text(t,.98-.09*(i%2),label,transform=ax.get_xaxis_transform(),ha='center',va='top',color=COLORS['red'],fontsize=8)


def legend(ax): ax.legend(loc='upper left',bbox_to_anchor=(0,-.13),ncol=3,frameon=False,fontsize=9)


def charts(f,z,ll,fw,rg,out,show):
    ice='ICE BofA via FRED'; mixed='ICE BofA via FRED; Yahoo Finance adjusted closes'
    for c,lab,others in [('CCC_minus_BB','CCC minus BB',['B_minus_BB']),('HY_OAS','High-yield OAS',[])]:
        b=f[[c]+others].dropna(how='all'); fig,ax=canvas(f'{lab} | credit stress','Available OAS history | red dotted lines = selected event dates','Basis points',ice)
        ax.plot(b.index,b[c],label=lab,color=COLORS['navy'],lw=1.8)
        if others: ax.plot(b.index,b[others[0]],label='B minus BB',color=COLORS['gold'],lw=1.5); legend(ax)
        dates(ax,b.index); save(fig,out,c.lower()+'_history',show)
    fig,ax=canvas('Credit stress | rolling z-scores','Current observation versus prior 252 valid observations','Standard deviations',ice)
    for c,label,color in [('CCC_minus_BB','CCC minus BB','navy'),('HY_OAS','HY OAS','emerald'),('B_minus_BB','B minus BB','gold')]:
        v=z[f'{c}__z252']; ax.plot(v.index,v,label=label,color=COLORS[color],lw=1.6)
    valid=z['HY_OAS__z252'].dropna();
    if not valid.empty: ax.set_xlim(valid.index.min(),f.index[-1]); dates(ax,valid.index)
    for y in (-1,0,1): ax.axhline(y,color=MUTED,ls='--' if y else '-',lw=.8)
    legend(ax); save(fig,out,'rolling_zscores',show)
    fig,ax=canvas('Does lower-quality credit lead HY stress?','Five-session changes | positive lag = signal leads HY | overlapping estimates','Pearson correlation',ice)
    b=ll[(ll.target=='HY OAS') & ll.signal.isin(['CCC-BB','B-BB','CCC OAS'])]; lags=sorted(b.lag.unique()); x=np.arange(len(lags));
    for i,(s,c) in enumerate([('CCC-BB','navy'),('B-BB','gold'),('CCC OAS','emerald')]):
        v=b[b.signal==s].set_index('lag').reindex(lags); ax.bar(x+(i-1)*.24,v.pearson,.23,label=s,color=COLORS[c])
    ax.set_xticks(x,lags); ax.set_xlabel('Lag (SPY sessions)'); ax.set_ylim(-1,1); ax.axhline(0,color=MUTED,lw=.8); legend(ax); save(fig,out,'lead_lag_hy',show)
    # Forward means for high stress vs all eligible dates; annotate n, omit n<10 from chart.
    for target,unit in [('HY OAS','Basis points'),('BB OAS','Basis points'),('HYG','Return (%)'),('SPY','Return (%)')]:
        b=fw[(fw.signal=='CCC-BB level')&(fw.target==target)&(fw.delay==1)&(fw['sample']=='Common OAS-era dates')&(~fw.nonoverlap)&fw.group.isin(['All eligible','Elevated (z >= 1)','Neutral (-1 < z < 1)'])]
        fig,ax=canvas(f'After CCC-BB stress | {target}','Mean forward change | 1-session assumed delay | n shown; overlapping samples',unit,ice if target.endswith('OAS') else mixed)
        x=np.arange(3); plotted=[]
        for i,(g,c) in enumerate([('All eligible','gold'),('Neutral (-1 < z < 1)','emerald'),('Elevated (z >= 1)','navy')]):
            v=b[b.group==g].set_index('horizon').reindex(HORIZONS); vals=v['mean'].where(v.n>=10)
            bars=ax.bar(x+(i-1)*.25,vals,.24,label=g,color=COLORS[c]); plotted.extend(vals.dropna().tolist())
            for rect,n,val in zip(bars,v.n,vals):
                if pd.notna(val): ax.annotate(f'n={int(n)}',(rect.get_x()+rect.get_width()/2,val),xytext=(0,4 if val>=0 else -4),textcoords='offset points',ha='center',va='bottom' if val>=0 else 'top',fontsize=8,color=INK)
        ax.set_xticks(x,[f'{h} sessions' for h in HORIZONS]); ax.axhline(0,color=MUTED,lw=.8); ax.margins(y=.25); legend(ax)
        if not plotted: ax.text(.5,.5,'Insufficient observations',transform=ax.transAxes,ha='center')
        save(fig,out,'forward_'+target.lower().replace(' ','_'),show)
    fig,ax=canvas('Historical corporate credit stress','Moody’s Baa minus 10Y Treasury | not high-yield OAS','Basis points','Moody’s / Federal Reserve via FRED')
    v=f.Baa_Treasury_proxy; ax.plot(v.index,v,color=COLORS['teal'],lw=1.4)
    for name,start,end in REGIMES:
        a=pd.Timestamp(start); b=pd.Timestamp(end) if end else f.index[-1]
        if a<=f.index[-1] and b>=f.index[0]: ax.axvspan(max(a,f.index[0]),min(b,f.index[-1]),color=COLORS['gold'],alpha=.10)
    dates(ax,v.index,False); save(fig,out,'historical_baa_proxy',show)
    fig,ax=canvas('Historical stress regimes | peak Baa spread','Selected historical windows | not HY OAS; unequal window lengths','Peak spread (bp)','Moody’s / Federal Reserve via FRED')
    b=rg[(rg.series=='Baa_Treasury_proxy')&(rg.n>0)]; bars=ax.bar(np.arange(len(b)),b.peak,color=COLORS['teal']); ax.set_xticks(np.arange(len(b)),b.regime,rotation=24,ha='right')
    for rect,val in zip(bars,b.peak): ax.annotate(f'{val:.0f}',(rect.get_x()+rect.get_width()/2,val),xytext=(0,4),textcoords='offset points',ha='center',fontsize=9)
    ax.margins(y=.15); save(fig,out,'historical_regime_peaks',show)


def main(data_dir=None,out_dir=None,show=True):
    folder=Path(data_dir) if data_dir else ROOT/'data'/'processed'; out=Path(out_dir) if out_dir else ROOT/'outputs'/'part2'; out.mkdir(parents=True,exist_ok=True)
    d,e,audit=load_inputs(folder); f=prepare(d,e); z=features(f); ll=lead_lag(f); fw=forward_study(z,f); cond=conditional_study(z,f); rg=regimes(f); snap=current_snapshot(f,z)
    print('PART 2 — HISTORICAL CREDIT STRESS AND DIVERGENCE')
    print('Observed SPY sessions:',len(f),'|',f.index[0].date(),'to',f.index[-1].date())
    print('OAS history:',f.HY_OAS.first_valid_index(),'to',f.HY_OAS.last_valid_index())
    print('No forward filling; signal z-scores use prior data only. Entry delay of 1/2 sessions assumed, not verified release times.')
    print('\nLatest indicator diagnostics (not an index):'); print(snap.to_string(index=False,float_format=lambda x:f'{x:.2f}'))
    print('\nCCC-BB level: average forward outcomes, common OAS era, 1-session delay:')
    view=fw[(fw.signal=='CCC-BB level')&fw.target.isin(['HY OAS','BB OAS','HYG','SPY'])&(fw.delay==1)&(fw['sample']=='Common OAS-era dates')&(~fw.nonoverlap)&fw.group.isin(['All eligible','Elevated (z >= 1)'])]
    print(view[['target','horizon','group','n','mean','median','positive_pct']].round(2).to_string(index=False))
    print('\nLead-lag with HY OAS (positive lag = candidate leads):')
    print(ll[(ll.target=='HY OAS')&ll.signal.isin(['CCC-BB','B-BB','CCC OAS'])].pivot(index='lag',columns='signal',values='pearson').round(2).to_string())
    for name,table,index in [('stress_features',z,True),('session_inputs',f,True),('lead_lag',ll,False),('forward_outcomes',fw,False),('conditional_outcomes',cond,False),('historical_regimes',rg,False),('latest_stress',snap,False)]:
        table.to_csv(out/f'{name}.csv',index=index,index_label='Date' if index else None)
    with plt.rc_context({'font.family':'DejaVu Sans','font.size':11,'axes.facecolor':'white'}): charts(f,z,ll,fw,rg,out,show)
    print('\nSaved 10 charts (PNG + SVG) and 7 CSVs to:',out)
    print('Exploratory only. Overlapping outcomes and clustered signals are not independent; nonoverlap checks are in CSV. No out-of-sample validation, causal or trading claims.')
    print('Check source permissions before public redistribution. Part 3 will construct the composite index.')
    return f,z,ll,fw,cond,rg,snap


if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--data-dir'); p.add_argument('--out-dir'); p.add_argument('--no-show',action='store_true'); a=p.parse_args(); main(a.data_dir,a.out_dir,not a.no_show)
