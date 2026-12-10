"""Part 5: conditional HYG valuation and hypothetical trade scenarios.
No network calls. Importable functions for the eventual Streamlit dashboard.
"""
from pathlib import Path
import argparse
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import statsmodels.api as sm
from part2 import read_frame
from macro_charts import PALETTE, INK, MUTED

ROOT = Path(__file__).resolve().parent
FACTORS = ['rates_bp', 'spread_bp']
SOURCE = 'ICE BofA and Federal Reserve via FRED; Yahoo Finance'


def load_market(folder):
    """Audit required series only; preserve missing observations on SPY sessions."""
    folder = Path(folder)
    d = read_frame(folder/'fred_daily.csv')
    e = read_frame(folder/'etf_prices.csv')
    a = pd.read_csv(folder/'data_audit.csv')
    for name, series, unit in [('HY_OAS', d.HY_OAS, 'bp'),
                               ('Treasury_5Y', d.Treasury_5Y, 'percent'),
                               ('HYG', e.HYG_Adj_Close, 'USD adjusted close'),
                               ('SPY', e.SPY_Adj_Close, 'USD adjusted close')]:
        v = series.dropna(); row = a[a['name']==name]
        if (v.empty or len(row)!=1 or row.iloc[0].unit!=unit or
            pd.Timestamp(row.iloc[0]['last'])!=v.index[-1] or
            int(row.iloc[0].observations)!=len(v) or
            not np.isclose(float(row.iloc[0].latest),v.iloc[-1])):
            raise ValueError(f'{name}: data/audit mismatch; rerun Part 1 and review.')
    if (d.HY_OAS.dropna()<0).any(): raise ValueError('Negative OAS; check source and units.')
    for c in ['HYG_Close','HYG_Adj_Close','SPY_Adj_Close']:
        if e[c].dropna().empty or (e[c].dropna()<=0).any(): raise ValueError(f'Invalid {c}')
    if not e.HYG_Close.notna().equals(e.HYG_Adj_Close.notna()):
        raise ValueError('HYG close/adjusted close coverage mismatch.')
    idx=e.SPY_Adj_Close.dropna().index
    idx=idx[idx.day_of_week<5]
    f=pd.DataFrame({'oas_bp':d.HY_OAS.reindex(idx),'treasury_pct':d.Treasury_5Y.reindex(idx),
                    'close':e.HYG_Close.reindex(idx),'adjusted':e.HYG_Adj_Close.reindex(idx)},index=idx)
    if f.dropna().empty: raise ValueError('No matched HYG, OAS and Treasury observations.')
    return f


def reference(f):
    v=f.dropna(); date=v.index[-1]; r=v.iloc[-1]
    return dict(as_of=str(date.date()), latest_session=str(f.index[-1].date()),
                session_lag=int(len(f.loc[date:])-1), close=float(r.close),
                oas_bp=float(r.oas_bp), treasury_pct=float(r.treasury_pct),
                latest_by_series={c:str(f[c].last_valid_index().date()) for c in f})


def duration_scenario(price, current_oas, target_oas, rates_bp, rate_duration=3., spread_duration=3.):
    """Instantaneous price shock, no carry. Rates/spread inputs in basis points."""
    vals=np.array([price,current_oas,target_oas,rates_bp,rate_duration,spread_duration],float)
    if not np.isfinite(vals).all() or price<=0 or min(current_oas,target_oas,rate_duration,spread_duration)<0:
        raise ValueError('Invalid price, OAS, shock or duration.')
    ds=target_oas-current_oas
    r=-rate_duration*rates_bp/10000; s=-spread_duration*ds/10000
    total=r+s
    if total<=-1: raise ValueError('Shock outside valid first-order model range (nonpositive price).')
    return dict(target_oas_bp=float(target_oas), spread_change_bp=float(ds), rates_change_bp=float(rates_bp),
                rates_return_pct=100*r, spread_return_pct=100*s, price_return_pct=100*total,
                modeled_price=price*(1+total))


def trade_pnl(entry, exit_price, shares, nav=1_000_000., risk_budget_pct=1.,
              distributions_per_share=0., borrow_cost=0., execution_cost=0.):
    """Signed shares: negative is short. Costs in total USD, distributions per share."""
    if not np.isfinite([entry,exit_price,shares,nav,risk_budget_pct,distributions_per_share,borrow_cost,execution_cost]).all() or min(entry,exit_price,nav,risk_budget_pct)<=0 or min(distributions_per_share,borrow_cost,execution_cost)<0 or not 0<risk_budget_pct<=100:
        raise ValueError('Invalid trade assumptions.')
    price_pnl=shares*(exit_price-entry); dist=shares*distributions_per_share
    pnl=price_pnl+dist-borrow_cost-execution_cost; budget=nav*risk_budget_pct/100
    return dict(shares=float(shares), gross_notional=abs(shares)*entry, price_pnl_usd=price_pnl,
                distributions_usd=dist, net_pnl_usd=pnl, return_on_nav_pct=100*pnl/nav,
                return_on_budget_pct=100*pnl/budget,
                return_on_notional_pct=100*pnl/(abs(shares)*entry) if shares else np.nan)


def put_spread_expiry(price, long_strike, short_strike, debit, contracts=1, multiplier=100):
    """Same-expiry long higher-strike put / short lower-strike put; terminal payoff only."""
    if (not np.isfinite([price,long_strike,short_strike,debit,contracts,multiplier]).all() or
        price<0 or not long_strike>short_strike>=0 or not 0<debit<long_strike-short_strike or
        contracts<=0 or contracts!=int(contracts) or multiplier<=0 or multiplier!=int(multiplier)):
        raise ValueError('Invalid debit put spread terms.')
    payoff=max(long_strike-price,0)-max(short_strike-price,0)
    risk=debit*contracts*multiplier; pnl=(payoff-debit)*contracts*multiplier
    return dict(expiry_price=float(price), net_pnl_usd=pnl, max_loss_usd=risk,
                max_profit_usd=(long_strike-short_strike-debit)*contracts*multiplier,
                breakeven=long_strike-debit, return_on_debit_pct=100*pnl/risk)


def historical_changes(f,h):
    """Compute on session grid BEFORE dropping missing values; no forward fill."""
    if h<1 or int(h)!=h: raise ValueError('Horizon must be a positive session count.')
    return pd.DataFrame({'rates_bp':100*(f.treasury_pct-f.treasury_pct.shift(h)),
                         'spread_bp':f.oas_bp-f.oas_bp.shift(h),
                         'return_pct':100*(f.adjusted/f.adjusted.shift(h)-1)},index=f.index).dropna()


def fit_sensitivity(f,h=1):
    """Full-sample OLS/HAC. Chronological holdout is conditional, NOT a forecast."""
    a=historical_changes(f,h)
    if len(a)<100: raise ValueError(f'Only {len(a)} matched {h}-session changes; need 100.')
    def fit(g):
        x=sm.add_constant(g[FACTORS],has_constant='add')
        if np.linalg.matrix_rank(x.to_numpy())<x.shape[1]: raise ValueError('Rank-deficient sensitivity model.')
        return sm.OLS(g.return_pct,x).fit(cov_type='HAC',cov_kwds={'maxlags':max(5,h)})
    full=fit(a); ci=full.conf_int(); split=a.index[int(.7*len(a))]
    # Purge training rows whose ending date is on/after the first test window start.
    split_pos=f.index.get_loc(split); cutoff=f.index[split_pos-h]
    train=a[a.index<cutoff]; test=a[a.index>=split]
    old=fit(train); predicted=old.predict(sm.add_constant(test[FACTORS],has_constant='add'))
    baseline=-.03*(test.rates_bp+test.spread_bp)
    report=pd.DataFrame([dict(horizon=h,factor=c,beta=float(full.params[c]),lower95=float(ci.loc[c,0]),
                              upper95=float(ci.loc[c,1]),p_value=float(full.pvalues[c]),n=len(a),r2=float(full.rsquared),
                              first=str(a.index[0].date()),last=str(a.index[-1].date()),
                              min_shock=float(a[c].min()) if c in FACTORS else np.nan,
                              max_shock=float(a[c].max()) if c in FACTORS else np.nan) for c in ['const']+FACTORS])
    check=dict(horizon=h,n_train=len(train),n_test=len(test),train_last=str(train.index[-1].date()),
               test_first=str(test.index[0].date()),test_window_start=str(cutoff.date()),
               conditional_rmse_pct=float(np.sqrt(np.mean((test.return_pct-predicted)**2))),
               duration_3y_rmse_pct=float(np.sqrt(np.mean((test.return_pct-baseline)**2))),
               zero_rmse_pct=float(np.sqrt(np.mean(test.return_pct**2))))
    return report,check,a


def scenario_grid(ref, targets, rates, rate_duration=3., spread_duration=3., shares=-100,
                  nav=1_000_000., risk_budget_pct=1., empirical=None):
    rows=[]
    for target in targets:
        for shock in rates:
            r=duration_scenario(ref['close'],ref['oas_bp'],target,shock,rate_duration,spread_duration)
            r.update(trade_pnl(ref['close'],r['modeled_price'],shares,nav,risk_budget_pct))
            if empirical is not None:
                b=empirical.set_index('factor'); ds=r['spread_change_bp']
                r['empirical_shock_return_pct']=float(b.loc['rates_bp','beta']*shock+b.loc['spread_bp','beta']*ds)
                r['outside_historical_marginal_range']=bool(not (b.loc['rates_bp','min_shock']<=shock<=b.loc['rates_bp','max_shock'] and b.loc['spread_bp','min_shock']<=ds<=b.loc['spread_bp','max_shock']))
            rows.append(r)
    return pd.DataFrame(rows)


def canvas(title,sub,ylabel):
    fig,ax=plt.subplots(figsize=(11,5.8),facecolor='white'); fig.subplots_adjust(left=.14,right=.94,top=.77,bottom=.22)
    for side in ['top','right','left']: ax.spines[side].set_visible(False)
    ax.spines['bottom'].set_color('#D3DAE0'); ax.grid(axis='y',color='#DDE3E8',lw=.8); ax.set_axisbelow(True)
    ax.tick_params(colors=MUTED,length=0); ax.set_ylabel(ylabel,color=MUTED)
    fig.text(.10,.93,title,fontsize=21,weight='bold',color=INK); fig.text(.10,.86,sub,fontsize=10,color=MUTED)
    fig.text(.10,.045,f'Data: {SOURCE} | Research and analysis: Luke Gillespie',fontsize=9,color=MUTED)
    return fig,ax


def save(fig,out,name,show):
    for ext in ['png','svg']: fig.savefig(out/f'{name}.{ext}',dpi=300,bbox_inches='tight',facecolor='white')
    if show: plt.show()
    plt.close(fig)


def charts(ref,grid,betas,options,out,show):
    fig,ax=canvas('HYG | spread and Treasury shock matrix',f"{ref['as_of']} | first-order modeled price ($), not a forecast",'Target HY OAS (bp)')
    p=grid.pivot(index='target_oas_bp',columns='rates_change_bp',values='modeled_price')
    im=ax.imshow(p.values,aspect='auto',cmap='RdYlGn',vmin=p.values.min(),vmax=p.values.max())
    ax.set_xticks(range(len(p.columns)),[f'{v:+g}' for v in p.columns]); ax.set_yticks(range(len(p.index)),[f'{v:g}' for v in p.index]); ax.set_xlabel('5Y Treasury yield change (bp)'); ax.grid(False)
    for i in range(len(p.index)):
        for j in range(len(p.columns)): ax.text(j,i,f'{p.iloc[i,j]:.2f}',ha='center',va='center',fontsize=9,color='#172630',bbox=dict(facecolor='white',alpha=.65,edgecolor='none',pad=1))
    fig.colorbar(im,ax=ax,label='Modeled HYG price ($)'); save(fig,out,'hyg_price_matrix',show)
    fig,ax=canvas('HYG | credit spread repricing','Instantaneous duration approximation | no distributions, financing or convexity','Modeled HYG price ($)')
    for i,shock in enumerate(sorted(grid.rates_change_bp.unique())):
        g=grid[grid.rates_change_bp==shock].sort_values('target_oas_bp'); ax.plot(g.target_oas_bp,g.modeled_price,marker='o',ms=3,color=PALETTE[i%len(PALETTE)],label=f'{shock:+g} bp Treasury')
    ax.axhline(ref['close'],color=MUTED,ls='--',lw=.8); ax.axvline(ref['oas_bp'],color=MUTED,ls=':',lw=.8); ax.set_xlabel('Target HY OAS (bp)'); ax.legend(loc='upper left',bbox_to_anchor=(0,-.13),ncol=3,frameon=False,fontsize=9); fig.subplots_adjust(bottom=.27); save(fig,out,'hyg_spread_repricing',show)
    fig,ax=canvas('HYG | empirical sensitivity to rates and credit','Adjusted return OLS | 95% HAC intervals | conditional associations','Return change (pp) per +100 bp shock')
    for i,h in enumerate([1,20]):
        g=betas[(betas.horizon==h)&betas.factor.isin(FACTORS)].set_index('factor').loc[FACTORS]; v=100*g.beta.to_numpy(); low=100*g.lower95.to_numpy(); high=100*g.upper95.to_numpy()
        ax.bar(np.arange(2)+(i-.5)*.34,v,.34,color=PALETTE[i],label=f'{h}-session',yerr=np.maximum(0,np.vstack([v-low,high-v])),capsize=4)
    ax.set_xticks([0,1],['5Y Treasury yield','HY OAS']); ax.axhline(0,color=MUTED); ax.legend(frameon=False); save(fig,out,'historical_sensitivities',show)
    fig,ax=canvas('HYG | hypothetical trade P&L','Price-only P&L | signed share count | no costs or distributions in grid','P&L (USD)')
    for i,shock in enumerate([-100,0,100]):
        g=grid[grid.rates_change_bp==shock].sort_values('target_oas_bp'); ax.plot(g.target_oas_bp,g.net_pnl_usd,color=PALETTE[i],marker='o',ms=3,label=f'{shock:+g} bp Treasury')
    ax.axhline(0,color=MUTED,lw=.8); ax.set_xlabel('Target HY OAS (bp)'); ax.legend(frameon=False); save(fig,out,'share_trade_pnl',show)
    if options is not None:
        fig,ax=canvas('HYG | hypothetical debit put spread','Expiration payoff only | assumed strikes and debit, not option quotes','Net P&L (USD)')
        ax.plot(options.expiry_price,options.net_pnl_usd,color=PALETTE[1],lw=2); ax.axhline(0,color=MUTED,lw=.8); ax.axvline(options.breakeven.iloc[0],color=PALETTE[3],ls='--',label='Breakeven'); ax.set_xlabel('HYG price at expiration ($)'); ax.legend(frameon=False); save(fig,out,'put_spread_expiry',show)


def main(data_dir=None,out_dir=None,show=True,rate_duration=3.,spread_duration=3.,shares=-100,
         nav=1_000_000.,risk_budget_pct=1.,put=None):
    f=load_market(Path(data_dir) if data_dir else ROOT/'data'/'processed'); ref=reference(f)
    out=Path(out_dir) if out_dir else ROOT/'outputs'/'part5'; out.mkdir(parents=True,exist_ok=True)
    reports=[]; checks=[]
    for h in (1,20):
        r,c,_=fit_sensitivity(f,h); reports.append(r); checks.append(c)
    betas=pd.concat(reports,ignore_index=True); checks=pd.DataFrame(checks)
    targets=sorted(set([200.,300.,400.,500.,600.,800.,1000.,1200.,ref['oas_bp']]))
    rates=[-200,-100,-50,0,50,100,200]
    grid=scenario_grid(ref,targets,rates,rate_duration,spread_duration,shares,nav,risk_budget_pct,betas[betas.horizon==20])
    options=None
    if put is not None:
        long,short,debit,contracts=put
        options=pd.DataFrame([put_spread_expiry(p,long,short,debit,contracts) for p in np.linspace(min(short*.75,ref['close']*.6),max(long*1.15,ref['close']*1.2),161)])
        options.to_csv(out/'put_spread_expiry.csv',index=False)
        grid['put_spread_expiry_pnl_usd']=[put_spread_expiry(p,long,short,debit,contracts)['net_pnl_usd'] for p in grid.modeled_price]
        grid['put_spread_max_loss_usd']=debit*contracts*100
    elif (out/'put_spread_expiry.csv').exists():
        print('Note: prior optional put-spread files remain on disk; not refreshed in this run.')
    ref.update(rate_duration=rate_duration,spread_duration=spread_duration,shares=shares,nav=nav,risk_budget_pct=risk_budget_pct,put_assumptions=put)
    (out/'scenario_reference.json').write_text(json.dumps(ref,indent=2),encoding='utf-8')
    grid.to_csv(out/'hyg_scenario_grid.csv',index=False); betas.to_csv(out/'hyg_sensitivity.csv',index=False); checks.to_csv(out/'conditional_holdout.csv',index=False)
    print('PART 5 — HYG VALUATION AND SCENARIO MODELING'); print(json.dumps(ref,indent=2))
    print('Reference freshness is relative to local inputs only; not live quotes.')
    print('\nHistorical sensitivity (adjusted return percentage points per bp):')
    print(betas[['horizon','factor','beta','lower95','upper95','n','r2']].round(4).to_string(index=False))
    print('\nChronological conditional holdout (uses realized shocks, not forecasts):'); print(checks.round(4).to_string(index=False))
    print('\nUnchanged Treasury yield scenarios (price-only; zero costs):')
    print(grid[grid.rates_change_bp==0][['target_oas_bp','modeled_price','price_return_pct','net_pnl_usd','empirical_shock_return_pct','outside_historical_marginal_range']].round(2).to_string(index=False))
    charts(ref,grid,betas,options,out,show)
    print('\nSaved CSVs, reference JSON and charts:',out)
    print('Duration inputs are assumptions, not measured HYG duration. Empirical estimates exclude intercept; not prices or forecasts. No live fetch, actual trades or option quotes.')
    return ref,grid,betas,checks,options


if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--data-dir'); p.add_argument('--out-dir'); p.add_argument('--no-show',action='store_true'); p.add_argument('--rate-duration',type=float,default=3.); p.add_argument('--spread-duration',type=float,default=3.); p.add_argument('--shares',type=float,default=-100); p.add_argument('--nav',type=float,default=1_000_000.); p.add_argument('--risk-budget-pct',type=float,default=1.); p.add_argument('--put-spread',nargs=4,type=float,metavar=('LONG','SHORT','DEBIT','CONTRACTS')); a=p.parse_args()
    main(a.data_dir,a.out_dir,not a.no_show,a.rate_duration,a.spread_duration,a.shares,a.nav,a.risk_budget_pct,a.put_spread)
