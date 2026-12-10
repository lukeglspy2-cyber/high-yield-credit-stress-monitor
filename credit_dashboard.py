"""Part 6 — High-Yield Credit Stress Monitor. Run: streamlit run credit_dashboard.py"""
from pathlib import Path
import os
import subprocess
import sys
from refresh_data import active_data, read_status, cutoff
from datetime import datetime, timezone
import numpy as np
import pandas as pd
import streamlit as st
import plotly.graph_objects as go
from dashboard_data import load_dashboard, scenario, matrix, read_saved, ROOT
from part2 import prior_stats, lead_lag, regimes, SIGNALS
from part3 import PILLARS, LABELS, forward_study
from part5 import put_spread_expiry
from macro_charts import PALETTE

st.set_page_config(page_title='High-Yield Credit Stress Monitor',layout='wide')
OUT=ROOT/'outputs'
CLOUD_MODE=globals().get('CLOUD_MODE',False)
RESEARCH_DATE=None
SOURCE='ICE BofA, Moody’s, Federal Reserve, CBOE via FRED; Yahoo Finance | Research and analysis: Luke Gillespie'

def signature(folder):
    return tuple((p.name,p.stat().st_mtime_ns,p.stat().st_size) for p in [folder/n for n in ['fred_daily.csv','etf_prices.csv','data_audit.csv']])

@st.cache_data(show_spinner=False)
def cached_load(folder, stamp):
    return load_dashboard(Path(folder))

@st.cache_data(show_spinner=False)
def diagnostics(f,r):
    return lead_lag(f),regimes(f),forward_study(f,r)

def layout(fig,title,y):
    fig.update_layout(title=title,yaxis_title=y,template='plotly_white',height=390,margin=dict(l=55,r=30,t=60,b=55),legend=dict(orientation='h',y=-.2),font=dict(color='#182C3A'),hovermode='x unified')
    return fig

def line(frame,title,y,range_=None,bands=False):
    fig=go.Figure()
    for i,c in enumerate(frame.columns):
        fig.add_trace(go.Scatter(x=frame.index,y=frame[c],name=c,mode='lines',line=dict(color=PALETTE[i%len(PALETTE)],width=2),connectgaps=False))
    if bands:
        for lo,hi,color in [(0,20,'#168578'),(20,40,'#87B8B2'),(40,60,'#C9C4AB'),(60,80,'#C58A38'),(80,100,'#C94D4D')]:
            fig.add_hrect(y0=lo,y1=hi,fillcolor=color,opacity=.10,line_width=0,layer='below')
    layout(fig,title,y)
    if range_: fig.update_yaxes(range=range_)
    st.plotly_chart(fig,use_container_width=True); st.caption(SOURCE)

def table(f): st.dataframe(f,hide_index=True,use_container_width=True)

def bar(f,x,y,title,unit):
    fig=go.Figure(go.Bar(x=f[x],y=f[y],marker_color=PALETTE[1],customdata=f['n'] if 'n' in f else None))
    st.plotly_chart(layout(fig,title,unit),use_container_width=True)

def saved(part,name,required):
    try: f=read_saved(OUT/part/name,required)
    except (ValueError,OSError) as exc: st.warning(str(exc)); return None
    if f is None: st.info(f'Optional saved study unavailable: run {part}.py in JupyterLab.'); return None
    if CLOUD_MODE:
        st.caption('Saved historical research, not refitted daily. Input LGCSI date: '+str(RESEARCH_DATE or 'unavailable')+'.')
    else:
        st.caption('Saved research output, not recalculated by this dashboard. File modified '+datetime.fromtimestamp((OUT/part/name).stat().st_mtime,timezone.utc).strftime('%Y-%m-%d %H:%M UTC')+'. May predate the displayed market snapshot.')
    return f

def fmt_delta(v): return None if v is None or pd.isna(v) else f'{v:+.2f} pts'

st.title('High-Yield Credit Stress Monitor')
st.caption('Luke Gillespie | Corporate credit research terminal | LGCSI v1.0')
st.sidebar.header('Research inputs')
reload_requested=st.sidebar.button('Reload latest snapshot')
if reload_requested: cached_load.clear(); diagnostics.clear()
if not CLOUD_MODE and os.environ.get('LGCSI_LOCAL_REFRESH')=='1' and st.sidebar.button('Fetch latest market data'):
    with st.spinner('Fetching and validating source data...'):
        result=subprocess.run([sys.executable,str(ROOT/'refresh_data.py')],cwd=ROOT,capture_output=True,text=True)
    if result.returncode==0:
        cached_load.clear(); diagnostics.clear(); st.sidebar.success('Refresh completed. Latest available data loaded.')
    else:
        st.sidebar.error('Refresh failed or is already running. Previous snapshot retained.')
        with st.sidebar.expander('Refresh log'): st.code((result.stdout+'\n'+result.stderr)[-8000:])
if CLOUD_MODE:
    import tempfile, json
    from cloud_snapshot import latest_artifact, latest_run, download, unpack
    @st.cache_data(ttl=300,show_spinner=False)
    def cloud_fetch(repo,token):
        a=latest_artifact(repo,token)
        if not a: raise RuntimeError('No successful cloud snapshot yet')
        return download(repo,token,a['id']),latest_run(repo,token)
    if reload_requested: cloud_fetch.clear()
    try:
        repo=str(st.secrets['LGCSI_CLOUD_REPO']); token=str(st.secrets['LGCSI_CLOUD_TOKEN'])
    except Exception:
        st.error('Cloud snapshot connection is not configured. Check Streamlit Secrets.'); st.stop()
    cloud_tmp=tempfile.TemporaryDirectory(prefix='lgcsi-')
    base=Path(cloud_tmp.name)
    try:
        blob,job=cloud_fetch(repo,token)
        status=unpack(blob,base)
        st.session_state['last_cloud_blob']=blob
    except Exception:
        previous=st.session_state.get('last_cloud_blob')
        if previous is None:
            st.error('No validated cloud snapshot available. Check the private GitHub Actions workflow and credentials.'); st.stop()
        try: status=unpack(previous,base)
        except Exception:
            st.error('Previous cloud snapshot could not be validated.'); st.stop()
        job=None
        st.warning('Cloud refresh retrieval failed. Showing the last validated snapshot in this session.')
    DATA=base/'processed'; OUT=base/'research'
    if (OUT/'metadata.json').is_file():
        RESEARCH_DATE=json.loads((OUT/'metadata.json').read_text(encoding='utf-8')).get('input_score_date')
    if job:
        st.caption(f"Latest cloud job: {job['created_at']} | {job['status']} | {job['conclusion'] or 'pending'}")
        if job['status']!='completed' or job['conclusion']!='success':
            st.warning('Latest scheduled job has not succeeded; displaying the last successful publication.')
    data=load_dashboard(DATA)
else:
    try:
        DATA=active_data(ROOT)
        status=read_status(ROOT)
        data=cached_load(str(DATA),signature(DATA))
    except Exception as exc:
        st.error(f'Local input validation failed: {exc}'); st.info('Run Part 1 in the project folder and review its audit. No fictional data are substituted.'); st.stop()
f=data['frame']; r=data['history']; p=data['pillars']; s=data['summary']; ref=data['reference']; audit=data['audit']
latest=f.index[-1]; start_all=f.index[0]
period=st.sidebar.selectbox('Chart history',['1 year','3 years','2025 onward','All available','Custom'],index=2)
start={'1 year':latest-pd.DateOffset(years=1),'3 years':latest-pd.DateOffset(years=3),'2025 onward':pd.Timestamp('2025-01-01'),'All available':start_all}.get(period,start_all)
end=latest
if period=='Custom':
    start=pd.Timestamp(st.sidebar.date_input('Start',max(start_all,latest-pd.DateOffset(years=1)).date(),min_value=start_all.date(),max_value=latest.date()))
    end=pd.Timestamp(st.sidebar.date_input('End',latest.date(),min_value=start_all.date(),max_value=latest.date()))
if start>end: st.error('Start must precede end.'); st.stop()
view=lambda x:x.loc[start:end]
st.sidebar.caption('Chart range affects historical charts only. Latest metrics, scenario reference and saved research use their own dates.')
st.sidebar.caption('Cloud snapshots are checked on app interaction (five-minute cache); scheduled source refresh runs independently.' if CLOUD_MODE else 'Reload reads the latest validated local snapshot. Source refresh runs separately or via the local fetch button.')
st.info(f"Latest available end-of-day snapshot | SPY: {latest.date()} | LGCSI: {s['score_date']} | HYG scenario reference: {ref['as_of']}. Not intraday quotes.")
if status:
    st.caption(f"Last refresh attempt (UTC): {status['attempt_utc']} | {status['state']} | Requested cutoff: {status['requested_end']}")
    if status['state']=='failed': st.warning('Latest refresh failed; displaying last validated snapshot. '+status.get('error',''))
    elif status['state']=='running': st.warning('Refresh in progress; displaying last validated snapshot.')
else: st.warning('Daily refresh not yet run. Showing original Part 1 snapshot.')
if (pd.Timestamp(cutoff())-pd.Timestamp(s['score_date'])).days>3:
    st.warning('LGCSI observation is more than three calendar days behind the completed-session cutoff. Check source availability and refresh status.')
if s['session_lag'] or ref['session_lag']: st.warning('One or more complete observations lag the latest local SPY session. See data coverage.')
review=DATA/'review.txt'
if review.exists() and not review.read_text(encoding='utf-8').startswith('No download/parse failures'):
    st.warning('Part 1 reported source review items. Inspect the Data & methodology tab.')

tabs=st.tabs(['LGCSI overview','Credit markets','Historical stress','Macro & validation','HYG scenario lab','Data & methodology'])
with tabs[0]:
    st.subheader('Luke Gillespie Credit Stress Index (LGCSI)')
    cols=st.columns(4)
    cols[0].metric('LGCSI / 100',f"{s['score']:.2f}",fmt_delta(s['change_1']),delta_color='inverse')
    cols[1].metric('Regime',s['regime']); cols[2].metric('Stress level',f"{s['stress_level']:.2f}"); cols[3].metric('Stress momentum',f"{s['stress_momentum']:.2f}")
    st.caption(f"5-session change: {fmt_delta(s['change_5']) or 'unavailable'} | 20-session change: {fmt_delta(s['change_20']) or 'unavailable'} | {s['scored_sessions']} fully scored sessions. Weighted trailing percentiles, not crisis probability.")
    line(view(r[['LGCSI']]),'LGCSI | historical stress','Score (0–100)',[0,100],True)
    line(view(r[['stress_level','stress_momentum','LGCSI']].rename(columns={'stress_level':'Stress level','stress_momentum':'Spread momentum'})),'Stress level vs. momentum','Score (0–100)',[0,100])
    date=pd.Timestamp(s['score_date']); breakdown=pd.DataFrame({'Pillar':list(PILLARS),'Weight (%)':[100*w for w,_ in PILLARS.values()],'Score':p.loc[date].values,'Points':data['contributions'].loc[date].values})
    fig=go.Figure(go.Bar(x=breakdown.Score,y=breakdown.Pillar,orientation='h',marker_color=PALETTE[:5],text=breakdown.Score.round(1),textposition='auto')); layout(fig,'Latest pillar scores',''); fig.update_xaxes(range=[0,100],title='Score'); fig.update_yaxes(autorange='reversed'); st.plotly_chart(fig,use_container_width=True)
    table(breakdown.round(2)); table(data['detail'].round(2)); st.caption('Five fixed weights; all eight components required. Levels and momentum are relative to prior valid observations.')
with tabs[1]:
    st.subheader('Corporate credit markets')
    cols=st.columns(4)
    for col,name in zip(cols,['HY_OAS','IG_OAS','CCC_OAS','CCC_minus_BB']):
        v=f[name].dropna(); col.metric(name.replace('_',' '),f'{v.iloc[-1]:,.0f} bp' if len(v) else 'N/A'); col.caption(str(v.index[-1].date()) if len(v) else 'No data')
    line(view(f[['HY_OAS','IG_OAS']]),'High-yield vs. investment-grade spreads','Basis points')
    line(view(f[['BB_OAS','B_OAS','CCC_OAS']]),'Spreads by credit rating','Basis points')
    line(view(f[['CCC_minus_BB','B_minus_BB','HY_minus_IG']]),'Credit quality divergence','Basis points')
    look=st.selectbox('Rolling diagnostic window (valid observations)',[30,60,252],index=2)
    z=pd.DataFrame({name:prior_stats(f[c],look)['z'] for name,c in SIGNALS.items() if c in f})
    selected=st.multiselect('Z-score series',list(z),default=[name for name in ['CCC-BB level','B-BB level','HY OAS level'] if name in z]);
    if selected: line(view(z[selected]),'Rolling spread diagnostics','Standard deviations')
    etfs=data['etfs']; tick=st.multiselect('ETF performance',['HYG','JNK','LQD','IEI','SPY'],default=['HYG','IEI','SPY']); cols=[t+'_Adj_Close' for t in tick if t+'_Adj_Close' in etfs]
    if cols:
        q=view(etfs[cols]).dropna();
        if len(q): line(100*q/q.iloc[0], 'ETF adjusted performance | common dates, rebased to 100','Index (100 = first common date)')
        else: st.info('No common ETF dates in this selection.')
with tabs[2]:
    st.subheader('Historical stress and forward outcomes')
    ll,rg,fw=diagnostics(f,r)
    line(view(f[['Baa_Treasury_proxy']]),'Long-run corporate credit proxy','Basis points'); st.caption('Baa yield minus 10Y Treasury is not HY OAS. Historical comparisons use unequal windows.')
    bar(rg[rg.series=='Baa_Treasury_proxy'],'regime','peak','Historical peak Baa spread','Basis points'); table(rg[rg.series=='Baa_Treasury_proxy'].round(2))
    target=st.selectbox('Lead–lag target',sorted(ll.target.unique())); v=ll[ll.target==target]; line(v.pivot(index='lag',columns='signal',values='pearson'),'Five-session change correlation | positive lag = candidate leads','Pearson r',[-1,1]); table(v.round(3))
    a,b,c,d=st.columns(4); target=a.selectbox('Forward target',list(fw.target.unique())); h=b.selectbox('Forward horizon',[5,20,60],index=1); delay=c.selectbox('Assumed publication delay',[1,2]); non=d.checkbox('Nonoverlapping within group')
    v=fw[(fw.target==target)&(fw.horizon==h)&(fw.delay==delay)&(fw.nonoverlap==non)]; bar(v[v.n>=10],'regime','mean','Forward outcomes by LGCSI regime',target); table(v.round(3)); st.caption('Full available sample, not filtered by chart range. Overlapping labels and clustered signals limit inference; n<10 omitted from chart. No trading recommendation.')
with tabs[3]:
    st.subheader('Macro drivers and predictive validation')
    st.warning('Part 4 did not establish reliable incremental forecasting value for LGCSI. Historical validation is exploratory, not a calibrated trading signal.')
    m=saved('part4','macro_regressions.csv',['target','specification','factor','beta','lower95','upper95','n','r2'])
    if m is not None and len(m):
        a,b=st.columns(2); t=a.selectbox('Macro target',list(m.target.unique())); spec=b.selectbox('Regression specification',list(m.specification.unique())); v=m[(m.target==t)&(m.specification==spec)]
        fig=go.Figure(go.Bar(x=v.factor,y=v.beta,error_y=dict(type='data',array=(v.upper95-v.beta).clip(lower=0),arrayminus=(v.beta-v.lower95).clip(lower=0),symmetric=False),marker_color=PALETTE[1])); st.plotly_chart(layout(fig,'Macro sensitivities | 95% HAC intervals',t),use_container_width=True); table(v.round(3))
    m=saved('part4','walk_forward_metrics.csv',['target','horizon','delay','sample','model','rmse','n'])
    if m is not None and len(m):
        a,b,c,d=st.columns(4); t=a.selectbox('Forecast target',list(m.target.unique())); h=b.selectbox('Forecast horizon',[5,20,60],index=1); delay=c.selectbox('Forecast delay',[1,2]); sample=d.selectbox('Forecast sample',list(m['sample'].unique())); v=m[(m.target==t)&(m.horizon==h)&(m.delay==delay)&(m['sample']==sample)]; bar(v,'model','rmse','Chronological forecast error | lower is better','RMSE'); table(v.round(3)); st.caption('Revised historical data; assumed delays, overlapping outcomes, short sample and no untouched final holdout.')
with tabs[4]:
    st.subheader('HYG valuation and hypothetical trade simulator')
    st.caption(f"Matched reference {ref['as_of']} | raw HYG close ${ref['close']:.2f} | HY OAS {ref['oas_bp']:.0f} bp | 5Y Treasury {ref['treasury_pct']:.2f}%")
    a,b,c,d=st.columns(4); target=a.number_input('Target HY OAS (bp)',min_value=0.,value=600.,step=25.); shock=b.number_input('5Y Treasury shock (bp)',value=0.,step=25.); dr=c.number_input('Rate duration (years)',min_value=0.,value=3.,step=.25); ds=d.number_input('Spread duration (years)',min_value=0.,value=3.,step=.25)
    a,b,c=st.columns(3); shares=a.number_input('Signed shares (negative = short)',value=-100,step=10); nav=b.number_input('Portfolio NAV ($)',min_value=1.,value=1000000.,step=10000.); budget=c.number_input('Risk budget (% NAV)',min_value=.01,max_value=100.,value=1.,step=.25)
    with st.expander('Optional trade costs and distributions'):
        a,b,c=st.columns(3); dist=a.number_input('Distributions per share ($)',min_value=0.,value=0.); borrow=b.number_input('Total borrow costs ($)',min_value=0.,value=0.); costs=c.number_input('Execution costs ($)',min_value=0.,value=0.)
    try:
        x=scenario(ref,target,shock,dr,ds,shares,nav,budget,dist,borrow,costs); a,b,c,d=st.columns(4); a.metric('Modeled HYG price',f"${x['modeled_price']:.2f}"); b.metric('Price return',f"{x['price_return_pct']:+.2f}%"); c.metric('Hypothetical net P&L',f"${x['net_pnl_usd']:+,.2f}"); d.metric('Return on risk budget',f"{x['return_on_budget_pct']:+.2f}%"); st.caption(f"Return on NAV {x['return_on_nav_pct']:+.3f}% | gross notional ${x['gross_notional']:,.2f} | rate effect {x['rates_return_pct']:+.2f}% | spread effect {x['spread_return_pct']:+.2f}%. Risk budget is not a loss cap.")
    except ValueError as exc: st.error(str(exc)); x=None
    grid=matrix(ref,sorted(set([200.,300.,ref['oas_bp'],400.,500.,600.,800.,1000.,1200.,target])),[-200,-100,-50,0,50,100,200],dr,ds)
    fig=go.Figure(go.Heatmap(x=[f'{n:+d}' for n in grid.columns],y=[f'{n:g}' for n in grid.index],z=grid.values,colorscale='RdYlGn',text=np.round(grid.values,2),texttemplate='%{text:.2f}',colorbar=dict(title='USD'))); layout(fig,'HYG | rate and spread shock matrix','Target HY OAS (bp)'); fig.update_xaxes(title='5Y Treasury shock (bp)'); fig.update_yaxes(autorange='reversed'); st.plotly_chart(fig,use_container_width=True)
    st.caption('Instantaneous first-order scenario, not a forecast. Durations are assumptions; broad OAS and 5Y Treasury are proxies. Large shocks may be unreliable; nonpositive price cells omitted.')
    st.markdown('**Debit put spread | expiration payoff**'); a,b,c,d=st.columns(4); k1=a.number_input('Long put strike',min_value=.01,value=75.); k2=b.number_input('Short put strike',min_value=0.,value=70.); debit=c.number_input('Net debit per share',min_value=.01,value=1.); n=d.number_input('Contracts',min_value=1,value=5,step=1)
    try:
        o=put_spread_expiry(x['modeled_price'] if x else ref['close'],k1,k2,debit,n); a,b,c,d=st.columns(4); a.metric('Max loss',f"${o['max_loss_usd']:,.2f}"); b.metric('Max profit',f"${o['max_profit_usd']:,.2f}"); c.metric('Breakeven',f"${o['breakeven']:.2f}"); d.metric('Scenario expiry P&L',f"${o['net_pnl_usd']:+,.2f}" if x else 'N/A'); prices=np.unique(np.r_[np.linspace(max(0,k2*.7),max(k1*1.25,ref['close']*1.2),150),k1,k2,o['breakeven']]); pay=[put_spread_expiry(v,k1,k2,debit,n)['net_pnl_usd'] for v in prices]; fig=go.Figure(go.Scatter(x=prices,y=pay,mode='lines',line=dict(color=PALETTE[1]))); fig.add_vline(x=o['breakeven'],line_dash='dash'); fig.add_hline(y=0); layout(fig,'Put spread payoff at expiry','Net P&L ($)'); fig.update_xaxes(title='HYG expiry price ($)'); st.plotly_chart(fig,use_container_width=True)
    except ValueError as exc: st.warning(str(exc))
    st.caption('Illustrative strikes/debit, no live options quotes, assignment, fees or pre-expiry valuation. Scenario assumes shocked price persists to expiration.')
    v=saved('part5','hyg_sensitivity.csv',['horizon','factor','beta','lower95','upper95','n','r2']);
    if v is not None: table(v.round(4))
    v=saved('part5','conditional_holdout.csv',['horizon','conditional_rmse_pct']);
    if v is not None: table(v.round(4))
with tabs[5]:
    st.subheader('Data coverage and methodology'); table(audit)
    if review.exists(): st.text(review.read_text(encoding='utf-8'))
    st.json(s); st.json(ref)
    st.markdown('''**Methodology**\n- LGCSI v1.0 uses strictly prior 252 valid observations per component, a 20-session momentum window, fixed weights of 25/25/20/15/15%, and no forward filling.\n- High scores indicate elevated relative stress, not a default or crisis probability.\n- ETF performance uses adjusted closes; scenario pricing uses raw HYG close.\n- FRED observation dates are not necessarily release dates. Low-frequency series are shown in the source audit and are not silently merged into daily scores.\n- Source history may be restricted; Baa proxy is not HY OAS. Review provider terms before public redistribution.\n- Part 7 fetches latest available end-of-day observations, validates a staged snapshot, and preserves the previous snapshot on failure. Historical studies saved by Parts 2–5 retain their own research dates. Source publication times are not verified; this is not an intraday feed.''')
    st.caption(SOURCE)
