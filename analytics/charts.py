"""Plotly presentation only; authoritative monetary values remain integer minor units."""
from html import escape
import json
import plotly.graph_objects as go

def figures(rows, expense_rows, allocation_rows, scale, fmt):
    charts={}
    def layout(fig):
        fig.update_layout(template='none',paper_bgcolor='#151B26',plot_bgcolor='#151B26',font=dict(color='#F3F4F6',family='Plus Jakarta Sans, sans-serif',size=12),margin=dict(l=62,r=22,t=20,b=65),hoverlabel=dict(bgcolor='#232B3B',font=dict(color='#F3F4F6',size=12)),showlegend=True,legend=dict(orientation='h',y=-0.22),autosize=True)
        return json.loads(fig.to_json())
    if any(r['income'] or r['expense'] for r in rows):
        f=go.Figure()
        for key,label,color in [('income','Income','#00F5A0'),('expense','Expenses','#F59E80')]:
            f.add_scatter(x=[r['month'].strftime('%b %Y') for r in rows],y=[r[key]/10**scale for r in rows],customdata=[fmt(r[key]) for r in rows],name=label,mode='lines+markers',line=dict(color=color,width=3,shape='spline',smoothing=.55),marker=dict(size=8,line=dict(color='#151B26',width=2)),hovertemplate='%{x}<br>%{customdata}<extra>'+label+'</extra>')
        f.update_xaxes(type='category',gridcolor='#232B3B');f.update_yaxes(gridcolor='#232B3B',zerolinecolor='#69758A',automargin=True)
        charts['trend']=layout(f)
    for key,items in [('expenses',expense_rows),('allocation',allocation_rows)]:
        if not items or any(r['value']<0 for r in items) or not sum(r['value'] for r in items): continue
        # Normalized geometry only; exact values supplied as text. Escaped labels are untrusted user data.
        total=sum(r['value'] for r in items)
        f=go.Figure(go.Pie(labels=[escape(r['name']) for r in items],values=[r['value']/total for r in items],customdata=[r['amount'] for r in items],marker=dict(colors=[r['color'] for r in items]),hole=.65,sort=False,textinfo='none',pull=0,hovertemplate='%{label}<br>%{customdata}<extra></extra>'))
        f.update_layout(showlegend=False);charts[key]=layout(f);charts[key]['layout']['showlegend']=False
    return charts


