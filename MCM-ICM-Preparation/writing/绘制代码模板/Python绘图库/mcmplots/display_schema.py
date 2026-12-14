"""按图型验证显示配置；默认值集中于此，拒绝不适用字段。"""
from __future__ import annotations

from copy import deepcopy
import math
from matplotlib import colors as mcolors, markers as mmarkers, lines as mlines
from .common import COLORS, need

KINDS = {'line','band','scatter','bubble','bar','grouped_bar','stacked_bar','histogram',
         'box','violin','heatmap','correlation','errorbar','prediction','residual','qq',
         'ecdf','tornado','radar','pareto','convergence','contour','surface','network','spatial','donut'}
BAR = {'bar','grouped_bar','stacked_bar'}
MATRIX = {'heatmap','correlation'}
NO_AXES = {'network','donut','radar'}
NO_GRID = MATRIX | NO_AXES | {'surface'}
CURVES = {'line','band','ecdf','radar','convergence'}
POINTS = {'scatter','bubble','prediction','residual','qq','pareto','spatial','errorbar'}
ID_ANNOTATIONS = {'scatter','bubble','pareto','spatial'}
ANNOTATIONS = ID_ANNOTATIONS | BAR | {'errorbar','tornado'}
SERIES = {'line','bar','grouped_bar','stacked_bar','radar','convergence'}
CONTINUOUS = MATRIX | {'contour','surface'}
POS = {'outside_top','outside_right','best','upper right','upper left','lower left',
       'lower right','right','center left','center right','lower center','upper center','center'}
COLS = {
 'line':('x ys',''), 'band':('x y lower upper',''), 'scatter':('x y','group color id'),
 'bubble':('x y size','group color id'), 'bar':('category value',''),
 'grouped_bar':('category ys',''), 'stacked_bar':('category ys',''),
 'histogram':('value','group'), 'box':('group value',''), 'violin':('group value',''),
 'heatmap':('row ys',''), 'correlation':('ys',''), 'errorbar':('category value lower upper',''),
 'prediction':('actual predicted','group'), 'residual':('predicted residual','group'),
 'qq':('value',''), 'ecdf':('value','group'), 'tornado':('parameter low high',''),
 'radar':('metric ys',''), 'pareto':('x y','group id'), 'convergence':('x ys',''),
 'contour':('x y z',''), 'surface':('x y z',''), 'network':('source target','weight'),
 'spatial':('x y','value id'), 'donut':('category value','')}
OPTIONS = {
 'line':'series_labels sort markers x_datetime legend legend_loc xlim ylim xtick_rotation',
 'band':'interval_label series_label sort x_datetime legend legend_loc xlim ylim xtick_rotation',
 'scatter':'identity marker_area alpha cmap colorbar_label legend legend_loc xlim ylim xtick_rotation',
 'bubble':'identity marker_area alpha cmap colorbar_label legend legend_loc max_marker_area size_label size_legend size_legend_values size_legend_loc size_legend_format xlim ylim xtick_rotation',
 'bar':'horizontal annotate fmt rotation xlim ylim xtick_rotation',
 'grouped_bar':'series_labels rotation legend legend_loc xlim ylim xtick_rotation',
 'stacked_bar':'normalize series_labels rotation legend legend_loc xlim ylim xtick_rotation',
 'histogram':'bins density legend legend_loc xlim ylim xtick_rotation',
 'box':'points xlim ylim xtick_rotation', 'violin':'points xlim ylim xtick_rotation',
 'heatmap':'vmin vmax cmap annotate fmt colorbar_label series_labels rotation xtick_rotation',
 'correlation':'vmin vmax cmap annotate fmt colorbar_label series_labels rotation xtick_rotation',
 'errorbar':'interval_label rotation legend legend_loc xlim ylim xtick_rotation',
 'prediction':'identity point_size legend_loc xlim ylim xtick_rotation',
 'residual':'residual_definition point_size legend_loc xlim ylim xtick_rotation',
 'qq':'xlim ylim xtick_rotation', 'ecdf':'legend_loc xlim ylim xtick_rotation',
 'tornado':'baseline low_label high_label legend_loc xlim ylim xtick_rotation',
 'radar':'series_labels legend_loc', 'pareto':'minimize connect_front legend_loc xlim ylim xtick_rotation',
 'convergence':'series_labels log_y legend_loc xlim ylim xtick_rotation',
 'contour':'levels cmap z_label color_limits xlim ylim xtick_rotation',
 'surface':'cmap z_label color_limits elev azim xlim ylim xtick_rotation',
 'network':'directed seed node_size', 'spatial':'point_size cmap color_label color_limits xlim ylim xtick_rotation',
 'donut':'center_label'}


def axis_roles(cfg):
    kind = cfg['kind']
    if kind in NO_AXES:
        return {}
    if kind in MATRIX:
        return {'x':'matrix','y':'matrix'}
    if kind in BAR:
        horizontal = cfg.get('display',{}).get('bar',{}).get('horizontal', cfg.get('options',{}).get('horizontal',False))
        return {'x':'numeric','y':'category'} if horizontal else {'x':'category','y':'numeric'}
    if kind in {'box','violin','errorbar'}:
        return {'x':'category','y':'numeric'}
    if kind == 'tornado':
        return {'x':'numeric','y':'category'}
    result = {'x':'numeric','y':'numeric'}
    if kind in {'line','band'} and cfg.get('options',{}).get('x_datetime',False):
        result['x'] = 'date'
    if kind == 'surface':
        result['z'] = 'numeric'
    return result


def has_colorbar(cfg):
    return cfg['kind'] in CONTINUOUS or (cfg['kind'] in {'scatter','bubble'} and bool(cfg['columns'].get('color'))) or (cfg['kind']=='spatial' and bool(cfg['columns'].get('value')))


def has_legend(cfg):
    k,c,o,d = cfg['kind'],cfg['columns'],cfg.get('options',{}),cfg.get('display',{})
    refs=d.get('reference_lines',{})
    if isinstance(refs,dict) and any(ref.get('enabled',True) and ref.get('label') for values in refs.values() if isinstance(values,list) for ref in values if isinstance(ref,dict)):
        return True
    if k in {'line','band','grouped_bar','stacked_bar','errorbar','radar','pareto','convergence','tornado','donut'}:
        return True
    if k in {'scatter','bubble','prediction'}:
        identity = d.get('identity_line',{}).get('enabled',o.get('identity',k=='prediction'))
        # 关闭等值线时允许已存在的关联图例块保留；没有handles则不绘制图例。
        return bool(c.get('group')) or identity or 'legend' in d
    return k in {'histogram','residual','ecdf'} and bool(c.get('group'))


def _axis_defaults(role, fs):
    d = dict(label_size=fs,label_pad=4,tick_size=fs,tick_pad=3.5,rotation=0)
    if role in {'numeric','date'}:
        d.update(limits=None,ticks=None,margin=None)
    if role == 'numeric':
        d.update(step=None,format=None,scientific=None)
    if role == 'date':
        d.update(date_format=None,date_interval=None)
    if role in {'category','matrix'}:
        d['tick_labels'] = None
    return d


def _grid(enabled=False):
    return dict(enabled=enabled,color='#DDDDDD',alpha=0.7,linestyle='-',linewidth=0.5)


def _ref(enabled=False,label=''):
    return dict(enabled=enabled,color='#555555',linestyle='--',linewidth=1.1,label=label)


def default_display(cfg):
    """返回该图、该列映射真正支持的模块；不存在的模块即不适用。"""
    k,c,o,s = cfg['kind'],cfg['columns'],cfg.get('options',{}),cfg.get('style',{})
    fs=s.get('font_size',12)
    result={}
    roles=axis_roles(cfg)
    if roles:
        result['axes']={axis:_axis_defaults(role,fs) for axis,role in roles.items()}
        if k=='surface':
            result['axes']['x']['label_pad']=15
            result['axes']['y']['label_pad']=15
        if k not in MATRIX | {'surface'}:
            result['axes']['spines']=dict(left=True,bottom=True,top=False,right=False,width=0.8)
        if k in {'scatter','bubble','prediction','spatial'}:
            result['axes']['equal']=k in {'prediction','spatial'}
    if k not in NO_GRID:
        ygrid=k not in {'scatter','bubble','prediction','residual','qq','contour','spatial','tornado'}
        xgrid=k=='tornado'
        if k in BAR and roles['x']=='numeric':
            ygrid,xgrid=False,True
        result['grid']={'horizontal':_grid(ygrid),'vertical':_grid(xgrid),'minor':_grid(False)}
    refkinds={'line','band','scatter','bubble','prediction','residual','pareto','convergence','contour','spatial'}|BAR|{'histogram','box','violin','errorbar','ecdf','tornado'}
    if k in refkinds:
        allowed={}
        if roles.get('y')=='numeric' and k not in {'histogram','ecdf'}:
            allowed['horizontal']=[]
        if roles.get('x') in {'numeric','date'}:
            allowed['vertical']=[]
        result['reference_lines']=allowed
    if k in {'scatter','bubble','prediction'}:
        result['identity_line']=_ref(k=='prediction','Equal values')
    if k in {'residual','tornado'}:
        result['zero_line']=_ref(True,'Zero change' if k=='tornado' else 'Zero residual')
    if k=='qq':
        result['normal_line']=_ref(True,'Normal reference')
    if has_legend(cfg):
        enabled=not(k in {'line','convergence'} and len(c.get('ys',[]))<2)
        result['legend']=dict(enabled=enabled,title='',position='outside_right' if k=='donut' else 'outside_top',columns=min(3,max(1,len(c.get('ys',[])))),font_size=fs,label_spacing=.5,column_spacing=2,handletextpad=.8,border=False,pad=.3,frame_alpha=1.)
    if has_colorbar(cfg):
        label=o.get('colorbar_label',o.get('color_label',o.get('z_label','Pearson r' if k=='correlation' else 'Value')))
        result['colorbar']=dict(enabled=True,label=label,orientation='vertical',position='right',shrink=.65 if k=='surface' else 1.,fraction=.05,pad=.12 if k=='surface' else .03,ticks=None,format=None,font_size=fs)
        result['colormap']=dict(name='RdBu_r' if k=='correlation' else 'viridis',reverse=False,limits=[-1,1] if k=='correlation' else None)
    if k not in CONTINUOUS|{'network','tornado'} and not(k in {'scatter','bubble'} and c.get('color')) and not(k=='spatial' and c.get('value')):
        result['colors']=deepcopy(s.get('colors',COLORS))
    if k in SERIES:
        result['series']={}
    if k in CURVES:
        result['line']=dict(enabled=True,linewidth=s.get('line_width',1.2),linestyle='-',alpha=1.)
        result['markers']=dict(enabled=k in {'line','radar'},marker='o',size=3 if k=='radar' else s.get('marker_size',5),edgecolor='none',edgewidth=0.,every=1)
    if k in POINTS:
        area={'prediction':28,'residual':25,'qq':23,'pareto':23,'spatial':40}.get(k,30)
        result['points']=dict(area=area,marker='o',alpha=.8,edgecolor='white',edgewidth=.35)
        if k=='bubble':del result['points']['area']
    if k in ANNOTATIONS:
        result['annotations']=dict(enabled=False,format='.1f',font_size=fs,color='#222222',offset=[0,4])
        if k in ID_ANNOTATIONS:
            result['annotations']['ids']=[]
            del result['annotations']['format']
        if k in BAR and roles['x']=='numeric':result['annotations']['offset']=[4,0]
    if k=='band':
        result['fill']=dict(enabled=True,alpha=.2,edgecolor='none',linewidth=0.)
        result['boundary']=dict(enabled=False,color=s.get('colors',COLORS)[0],linewidth=1.,linestyle=':')
    if k=='bubble':
        result['bubble']=dict(max_area=300.)
        result['size_legend']=dict(enabled=True,title=c['size'],values=None,format='.3g',position='outside_top',font_size=fs,pad=.3)
    if k in BAR:
        result['bar']=dict(horizontal=False,edgecolor='white',edgewidth=.4)
        if k=='grouped_bar':
            result['bar'].update(group_width=.8,gap=.06,hatches=True)
        else:
            result['bar']['width']=.65
        if k=='stacked_bar':
            result['bar']['total_labels']=False
    if k=='histogram':
        result['histogram']=dict(style='filled',alpha=.65 if c.get('group') else .9,edgecolor='auto',linewidth=.5)
    if k in {'box','violin'}:
        result['sample_points']=dict(enabled=True,area=9.,alpha=.55,jitter=.08,seed=2026,marker='o')
    if k=='box':
        result['box']=dict(width=.48,alpha=.28,edgecolor='#333333',linewidth=.9,median_color='#333333',median_width=1.3,whisker_color='#333333',whisker_width=.9,cap_color='#333333',cap_width=.9)
    if k=='violin':
        result['violin']=dict(width=.75,alpha=.28,edgecolor='auto',edgewidth=1.,median=True,mean=False,extrema=False)
    if k in MATRIX:
        result['heatmap']=dict(annotate=True,format='.2f' if k=='correlation' else '.1f',font_size=fs,text_color='auto',edges=True,edgecolor='white',edgewidth=.5,square=k=='correlation')
    if k=='correlation':
        result['matrix']=dict(triangle='full',diagonal=True)
    if k=='errorbar':
        result['interval']=dict(enabled=True,color='auto',linewidth=1.2,capsize=4.,capthick=1.2)
        # 中心点独立开关，大小为面积pt²。
        result['points']['enabled']=True
    if k=='radar':
        result['fill']=dict(enabled=True,alpha=.06,edgecolor='none',linewidth=0.)
        result['radar']=dict(rings=True,spokes=True,step=.25,label_pad=17.,scale_label=True,scale_label_size=fs,thresholds=[])
    if k=='tornado':
        old_colors=s.get('colors',COLORS)
        result['tornado']=dict(height=.52,alpha=1.,fill_color='#DDE5ED',edgecolor='none',edgewidth=0.,low_marker='o',high_marker='s',point_area=30.,low_color=old_colors[0],high_color=old_colors[1%len(old_colors)])
    if k=='pareto':
        result['pareto']=dict(highlight=True,front_color=COLORS[1],front_area=43.,front_linewidth=1.4,connect_front=False)
    if k=='contour':
        result['contour']=dict(filled=True,lines=False,line_color='auto',line_width=.8,labels=False,label_format='.1f',label_size=fs)
    if k=='surface':
        result['surface']=dict(elev=28.,azim=-55.,alpha=1.,edges=False,edgecolor='#555555',edgewidth=.4,grid=True,pane_color='#F2F2F2')
    if k=='network':
        result['network']=dict(node_size=700.,node_color=s.get('colors',COLORS)[0],node_edgecolor='white',node_edgewidth=1.,labels=True,label_color='white',label_size=fs,edge_color='#9AA5B1',edge_width_min=.7,edge_width_max=2.5,edge_alpha=1.,weight_labels=False,weight_format='.2g')
        if o.get('directed',False):
            result['network']['arrow_size']=15.
    if k=='donut':
        result['donut']=dict(width=.42,startangle=90.,clockwise=True,edgecolor='white',edgewidth=1.,center=True,center_label='Total',total=True,percent=False,percent_format='.1%',percent_distance=.8)
    return result


def _merge(base, updates, path='display'):
    need(isinstance(updates,dict),f'{path} 必须是对象。')
    for key,value in updates.items():
        need(key in base,f'{path}.{key} 不适用于此图，或字段拼写错误。')
        if isinstance(base[key],dict) and key!='series':
            _merge(base[key],value,f'{path}.{key}')
        else:
            base[key]=deepcopy(value)
    return base


def _num(v,path,minimum=None,strict=False):
    need(isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v),f'{path} 必须是有限数值。')
    if minimum is not None:
        need(v>minimum if strict else v>=minimum,f'{path} 必须{">" if strict else ">="}{minimum}。')


def _color(v,path,auto=False):
    need((auto and v=='auto') or mcolors.is_color_like(v),f'{path} 不是有效颜色。')


def _format(v,path):
    need(isinstance(v,str),f'{path} 必须是数字格式字符串。')
    try: format(1.23,v)
    except (ValueError,TypeError) as exc: raise ValueError(f'{path} 格式无效，请使用 .1f、.2g 等Python格式。') from exc


def _validate_leafs(obj,path='display'):
    boolkeys={'enabled','horizontal','hatches','total_labels','median','mean','extrema','annotate','edges','square','diagonal','rings','spokes','scale_label','highlight','connect_front','filled','lines','labels','grid','weight_labels','center','total','percent','clockwise','equal','left','bottom','top','right','border','reverse'}
    colorkeys={'color','edgecolor','text_color','median_color','whisker_color','cap_color','low_color','high_color','front_color','line_color','pane_color','node_color','node_edgecolor','label_color','edge_color','markeredgecolor','fill_color'}
    positive={'size','area','max_area','width','group_width','point_area','front_area','step','node_size','edge_width_max','fraction','shrink','date_interval'}
    nonnegative={'linewidth','edgewidth','every','jitter','gap','capsize','capthick','label_pad','tick_pad','pad','markeredgewidth','edge_width_min','edge_width','line_width','median_width','whisker_width','cap_width','node_edgewidth','front_linewidth'}
    for key,value in obj.items():
        p=f'{path}.{key}'
        if isinstance(value,dict):
            _validate_leafs(value,p)
        elif key in boolkeys and not(path.endswith('reference_lines') and key in {'horizontal','vertical'}):
            need(isinstance(value,bool),f'{p} 必须是 true/false。')
        elif key in colorkeys:
            auto=(p in {'display.interval.color','display.violin.edgecolor','display.histogram.edgecolor',
                        'display.heatmap.text_color','display.contour.line_color'})
            _color(value,p,auto=auto)
        elif key in {'alpha','frame_alpha','edge_alpha'}:
            _num(value,p,0); need(value<=1,f'{p} 不能大于1。')
        elif key in positive:
            if value is not None: _num(value,p,0,strict=True)
        elif key in nonnegative:
            _num(value,p,0)
        elif key.endswith('_size') or key=='font_size':
            _num(value,p,5)
        elif key in {'rotation','startangle','elev','azim','percent_distance','label_spacing','column_spacing','handletextpad','margin'}:
            if value is not None: _num(value,p,0 if key in {'margin','percent_distance','label_spacing','column_spacing','handletextpad'} else None)
        elif key=='columns':
            need(isinstance(value,int) and not isinstance(value,bool) and value>=1,f'{p} 必须是正整数。')
        elif key in {'linestyle'}:
            try: mlines.Line2D([],[],linestyle=value)
            except (ValueError,TypeError) as exc: raise ValueError(f'{p} 线型无效。') from exc
        elif key in {'marker','low_marker','high_marker'}:
            try: mmarkers.MarkerStyle(value)
            except (ValueError,TypeError) as exc: raise ValueError(f'{p} 标记形状无效。') from exc
        elif key in {'format','percent_format','weight_format','label_format'}:
            if value is not None: _format(value,p)
        elif key in {'label','title','center_label'}:
            need(isinstance(value,str),f'{p} 必须是文字。')
    if 'offset' in obj:
        need(isinstance(obj['offset'],list) and len(obj['offset'])==2,f'{path}.offset 必须是两个pt偏移值。')
        for v in obj['offset']: _num(v,f'{path}.offset')


def _validate_display(d,cfg):
    k=cfg['kind']; raw=cfg.get('display',{})
    _validate_leafs(d)
    if 'colors' in d:
        need(isinstance(d['colors'],list) and bool(d['colors']),'display.colors 必须是非空颜色列表。')
        for c in d['colors']: _color(c,'display.colors')
    if 'series' in d:
        need(isinstance(d['series'],dict),'display.series 必须是以原始列名为键的对象。')
        for key,value in d['series'].items():
            selected=cfg['columns'].get('ys',[cfg['columns'].get('value')])
            need(key in selected,f'display.series.{key} 不是已选择的系列列。')
            fields={'color','alpha'} if k in BAR else {'color','linestyle','linewidth','alpha','marker','markersize','markeredgecolor','markeredgewidth'}
            need(isinstance(value,dict) and not(set(value)-fields),f'display.series.{key} 含不适用的样式。')
            _validate_leafs(value,f'display.series.{key}')
            if 'markersize' in value: _num(value['markersize'],f'display.series.{key}.markersize',0,True)
    for axis,role in axis_roles(cfg).items():
        v=d['axes'][axis]; p=f'display.axes.{axis}'
        if v.get('limits') is not None:
            need(isinstance(v['limits'],list) and len(v['limits'])==2,f'{p}.limits 是两个递增端点。')
            if role=='date':
                import pandas as pd
                try: values=pd.to_datetime(v['limits'],errors='raise')
                except Exception as exc: raise ValueError(f'{p}.limits 日期无效。') from exc
                need(values[0]<values[1],f'{p}.limits 必须递增。')
            else:
                for n in v['limits']: _num(n,f'{p}.limits')
                need(v['limits'][0]<v['limits'][1],f'{p}.limits 必须递增。')
                if k in BAR and role=='numeric': need(v['limits'][0]<=0<=v['limits'][1],'柱状图数值轴范围必须包含0。')
        if v.get('ticks') is not None:
            need(isinstance(v['ticks'],list) and bool(v['ticks']),f'{p}.ticks 是非空刻度列表。')
            if role=='numeric':
                for n in v['ticks']: _num(n,f'{p}.ticks')
                need(all(a<b for a,b in zip(v['ticks'],v['ticks'][1:])),f'{p}.ticks 必须严格递增。')
        need(not(v.get('ticks') is not None and v.get('step') is not None),f'{p}.ticks 与 step 只能选择一个。')
        need(not(v.get('format') is not None and v.get('scientific') is not None),f'{p}.format 与 scientific 只能选择一个。')
        if v.get('scientific') is not None: need(isinstance(v['scientific'],bool),f'{p}.scientific 是布尔值。')
        if v.get('tick_labels') is not None: need(isinstance(v['tick_labels'],list) and all(isinstance(x,str) for x in v['tick_labels']),f'{p}.tick_labels 是文字列表。')
        if v.get('date_interval') is not None: need(isinstance(v['date_interval'],int) and not isinstance(v['date_interval'],bool),f'{p}.date_interval 是正整数天数。')
        if v.get('date_format') is not None: need(isinstance(v['date_format'],str),f'{p}.date_format 是strftime格式字符串。')
    for orientation,refs in d.get('reference_lines',{}).items():
        _validate_refs(refs,f'display.reference_lines.{orientation}',date=orientation=='vertical' and axis_roles(cfg).get('x')=='date')
    if 'radar' in d:
        _validate_refs(d['radar']['thresholds'],'display.radar.thresholds')
        need(0<d['radar']['step']<=1,'radar.step 必须在(0,1]。')
        for ref in d['radar']['thresholds']: need(0<=ref['value']<=1,'雷达阈值必须在[0,1]。')
    for key in ['legend','size_legend']:
        if key in d: need(d[key]['position'] in POS,f'{key}.position 无效。')
    if 'colorbar' in d:
        b=d['colorbar']; u=raw.get('colorbar',{})
        if 'orientation' in u and 'position' not in u: b['position']='bottom' if u['orientation']=='horizontal' else 'right'
        if 'position' in u and 'orientation' not in u: b['orientation']='horizontal' if u['position'] in {'top','bottom'} else 'vertical'
        need(b['position'] in {'left','right','top','bottom'},'colorbar.position 只能是left/right/top/bottom。')
        need(b['orientation'] in {'vertical','horizontal'},'colorbar.orientation 只能是vertical/horizontal。')
        need((b['position'] in {'left','right'})==(b['orientation']=='vertical'),'颜色条位置与方向不一致。')
        if b['ticks'] is not None:
            need(isinstance(b['ticks'],list) and bool(b['ticks']),'colorbar.ticks 是非空数值列表。')
            for x in b['ticks']: _num(x,'colorbar.ticks')
    if 'colormap' in d:
        import matplotlib
        cm=d['colormap']; need(isinstance(cm['name'],str) and cm['name'] in matplotlib.colormaps,'colormap.name 配色不存在。')
        if cm['limits'] is not None:
            need(isinstance(cm['limits'],list) and len(cm['limits'])==2,'colormap.limits 是两个端点。')
            for x in cm['limits']: _num(x,'colormap.limits')
            need(cm['limits'][0]<cm['limits'][1],'colormap.limits 必须递增。')
            if k=='correlation': need(cm['limits']==[-1,1],'相关矩阵颜色范围固定为[-1,1]。')
    if 'annotations' in d:
        a=d['annotations']
        if k in ID_ANNOTATIONS:
            need(isinstance(a['ids'],list),'annotations.ids 必须是列表。')
            need(all(isinstance(x,(str,int,float)) and not isinstance(x,bool) for x in a['ids']),'annotations.ids 每项应为字符串或数值ID。')
            if a['enabled']:need(cfg['columns'].get('id') and bool(a['ids']),'散点类标注须配置columns.id及非空annotations.ids。')
    if 'markers' in d:
        need(isinstance(d['markers']['every'],int) and not isinstance(d['markers']['every'],bool) and d['markers']['every']>=1,'markers.every 必须是正整数。')
    if k in {'line','ecdf','convergence'}:
        need(d['line']['enabled'] or d['markers']['enabled'],'折线与标记不能同时关闭。')
        need(d['line']['enabled'] or d['markers']['every']==1,'纯点显示不能跳过标记，否则会隐藏观测。')
    if k in CURVES:
        line,marker=d['line'],d['markers']
        if line['enabled']:
            need(line['linestyle'] not in {'',' ','None','none',None},'开启曲线时不能使用空线型；关闭请用line.enabled=false。')
        if line['enabled'] or marker['enabled']:need(line['alpha']>0,'已开启的曲线/标记透明度须大于0；关闭请使用对应enabled开关。')
        for key,sty in d.get('series',{}).items():
            if 'linewidth' in sty:need(sty['linewidth']>0,f'series.{key}.linewidth 必须大于0。')
            if 'alpha' in sty:need(sty['alpha']>0,f'series.{key}.alpha 必须大于0。')
            if line['enabled'] and 'linestyle' in sty:need(sty['linestyle'] not in {'',' ','None','none',None},f'series.{key}不能以空线型隐藏整条曲线。')
        if not line['enabled'] and marker['enabled']:
            need(marker['every']==1,'关闭连线时标记间隔必须为1，避免隐藏观测。')
            need(len(mmarkers.MarkerStyle(marker['marker']).get_path().vertices)>0,'纯点曲线不能使用空标记。')
            for key,sty in d.get('series',{}).items():
                if 'marker' in sty:need(len(mmarkers.MarkerStyle(sty['marker']).get_path().vertices)>0,f'series.{key}不能使用空标记隐藏观测。')
    if k=='radar':need(d['line']['enabled'] or d['markers']['enabled'] or (d['fill']['enabled'] and d['fill']['alpha']>0),'雷达图曲线、标记、可见填充不能全部关闭。')
    if k=='band': need(d['line']['enabled'] or d['markers']['enabled'] or (d['fill']['enabled'] and d['fill']['alpha']>0) or d['boundary']['enabled'],'区间带的中心线、标记、可见填充、边界不能全部关闭。')
    if 'points' in d and d['points'].get('enabled',True):
        need(d['points']['alpha']>0,'数据点透明度必须大于0，避免隐藏全部观测。')
        need(len(mmarkers.MarkerStyle(d['points']['marker']).get_path().vertices)>0,'数据点不能使用空标记。')
    if 'sample_points' in d and d['sample_points']['enabled']:
        need(d['sample_points']['alpha']>0,'原始样本点开启时透明度必须大于0。')
        need(len(mmarkers.MarkerStyle(d['sample_points']['marker']).get_path().vertices)>0,'原始样本点开启时不能使用空标记。')
    if 'line' in d and d['line']['enabled']:need(d['line']['linewidth']>0,'开启曲线时line.linewidth必须大于0。')
    for block in ['identity_line','zero_line','normal_line','boundary','interval']:
        if block in d and d[block]['enabled']:need(d[block]['linewidth']>0,f'开启{block}时linewidth必须大于0。')
    if k=='errorbar': need(d['points']['enabled'] or d['interval']['enabled'],'中心点与误差棒不能同时关闭。')
    if k=='contour':
        need(d['contour']['filled'] or d['contour']['lines'],'等高线填充和轮廓线不能同时关闭。')
        need(not d['contour']['labels'] or d['contour']['lines'],'轮廓数字需要先开启contour.lines。')
        need(d['contour']['filled'] or d['contour']['line_color']=='auto' or not d['colorbar']['enabled'],'仅固定色轮廓不代表连续颜色数值，请关闭colorbar或将contour.line_color设为auto。')
        if d['contour']['lines']:need(d['contour']['line_width']>0,'等高轮廓线开启时line_width必须大于0。')
    if k=='donut': need(0<d['donut']['width']<=1,'donut.width 必须在(0,1]。')
    if k=='grouped_bar': need(0<=d['bar']['gap']<1,'bar.gap 必须在[0,1)。')
    if k=='network': need(d['network']['edge_width_min']<=d['network']['edge_width_max'],'网络边宽最小值不能大于最大值。')
    if k=='pareto' and (d['pareto']['highlight'] or d['pareto']['connect_front']):need(d['pareto']['front_linewidth']>0,'Pareto前沿强调/连线开启时front_linewidth必须大于0。')
    if k=='histogram': need(d['histogram']['style'] in {'filled','step'},'histogram.style 只能是filled或step。')
    if k=='correlation': need(d['matrix']['triangle'] in {'full','upper','lower'},'matrix.triangle 只能是full/upper/lower。')
    if 'sample_points' in d:
        need(isinstance(d['sample_points']['seed'],int) and not isinstance(d['sample_points']['seed'],bool),'sample_points.seed 是整数。')
    if k=='bubble' and d['size_legend']['values'] is not None:
        need(isinstance(d['size_legend']['values'],list) and bool(d['size_legend']['values']),'size_legend.values 是非空正数列表。')
        for v in d['size_legend']['values']: _num(v,'size_legend.values',0,True)


def _validate_refs(refs,path,date=False):
    need(isinstance(refs,list),f'{path} 必须是列表。')
    for index,ref in enumerate(refs):
        p=f'{path}[{index}]'; need(isinstance(ref,dict),f'{p} 必须是对象。')
        need(not(set(ref)-{'enabled','value','label','color','linestyle','linewidth'}),f'{p} 含未知字段。')
        need('value' in ref,f'{p} 缺少value。')
        for key,value in _ref(True).items(): ref.setdefault(key,value)
        _validate_leafs(ref,p)
        if ref['enabled']:need(ref['linewidth']>0,f'{p}.linewidth 开启参考线时须大于0。')
        if date:
            import pandas as pd
            try: value=pd.to_datetime(ref['value'],errors='raise')
            except Exception as exc: raise ValueError(f'{p}.value 不是有效日期。') from exc
            need(not pd.isna(value),f'{p}.value 日期不能为空。')
        else: _num(ref['value'],f'{p}.value')


def validate_legacy(cfg):
    """在engine合并全局style前调用，只检查用户实际提供的旧字段。"""
    k=cfg['kind']; need(k in KINDS,f'未知图型：{k}')
    c=cfg.get('columns',{}); need(isinstance(c,dict),'columns 必须是对象。')
    required,optional=COLS[k]; fields=set(required.split())|set(optional.split())
    need(not(set(c)-fields),f'{k} 的columns包含不适用字段：{set(c)-fields}')
    need(set(required.split())<=set(c),f'{k} 缺少columns字段：{set(required.split())-set(c)}')
    for key,value in c.items():
        if key=='ys': need(isinstance(value,list) and value and all(isinstance(x,str) and x for x in value),'columns.ys 必须是非空列名列表。')
        else: need(isinstance(value,str) and bool(value),'columns各角色必须映射到非空列名。')
    need(not(c.get('group') and c.get('color')),'group与连续color映射不能同时使用。')
    o=cfg.get('options',{}); need(isinstance(o,dict),'options 必须是对象。')
    need(not(set(o)-set(OPTIONS[k].split())),f'{k} 的options包含未知或不适用字段：{set(o)-set(OPTIONS[k].split())}')
    for key in {'legend','identity','horizontal','annotate','points','markers','sort','x_datetime','density','normalize','log_y','connect_front','directed','size_legend'} & set(o):
        need(isinstance(o[key],bool),f'options.{key} 必须是true/false。')
    if 'seed' in o:need(isinstance(o['seed'],int) and not isinstance(o['seed'],bool) and o['seed']>=0,'options.seed 必须是非负整数。')
    labels=cfg.get('labels',{}); need(isinstance(labels,dict),'labels 必须是对象。')
    need(not(set(labels)-{'x','y','z','title'}),'labels 包含未知字段。')
    for key,value in labels.items():
        need(isinstance(value,str),f'labels.{key} 必须是文字。')
        if key in {'x','y'} and k in NO_AXES: need(not value,f'{k} 不使用普通x/y坐标标签。')
        if key=='z': need(k=='surface',f'{k} 不使用z轴标签。')
    s=cfg.get('style',{}); need(isinstance(s,dict),'style 必须是对象。')
    if 'colors' in s: need(not has_colorbar(cfg) or k in {'bubble','scatter','spatial'},f'{k} 只用连续配色，style.colors不适用。')
    if 'line_width' in s: need(k in CURVES or k=='errorbar',f'{k} 不使用通用曲线line_width。')
    if 'marker_size' in s: need(k in CURVES,f'{k} 不使用通用曲线marker_size。')


def resolve_display(cfg):
    """旧options先迁移，再由显式display覆盖；不修改调用方的原配置。"""
    raw=cfg.get('display',{})
    need(isinstance(raw,dict),'display 必须是对象。')
    for name,value in raw.items():
        if name=='colors':need(isinstance(value,list),'display.colors 必须是列表。')
        else:need(isinstance(value,dict),f'display.{name} 必须是对象。')
    d=default_display(cfg); o=cfg.get('options',{}); k=cfg['kind']; roles=axis_roles(cfg)
    def put(module,key,old):
        if module in d and old in o: d[module][key]=deepcopy(o[old])
    for key in ['legend','legend_loc']:
        if 'legend' in d and key in o: d['legend']['enabled' if key=='legend' else 'position']=o[key]
    if 'markers' in d and 'markers' in o: d['markers']['enabled']=o['markers']
    if 'identity_line' in d and 'identity' in o: d['identity_line']['enabled']=o['identity']
    if 'points' in d:
        put('points','area','point_size'); put('points','area','marker_area'); put('points','alpha','alpha')
    if 'sample_points' in d: put('sample_points','enabled','points')
    if 'bar' in d: put('bar','horizontal','horizontal')
    if 'annotations' in d:
        put('annotations','enabled','annotate')
        if 'fmt' in o: d['annotations']['format']=o['fmt'][1:] if o['fmt'].startswith('%') else o['fmt']
    if 'heatmap' in d:
        put('heatmap','annotate','annotate'); put('heatmap','format','fmt')
    if 'colorbar' in d:
        for old in ['colorbar_label','color_label','z_label']: put('colorbar','label',old)
    if 'colormap' in d:
        put('colormap','name','cmap'); put('colormap','limits','color_limits')
        if 'vmin' in o or 'vmax' in o:
            need('vmin' in o and 'vmax' in o,'旧配置vmin/vmax需要成对提供；新配置请使用display.colormap.limits。')
            d['colormap']['limits']=[o['vmin'],o['vmax']]
    for key,role in roles.items():
        old=key+'lim'
        if old in o:
            need(role in {'numeric','date'},f'{old} 不能裁切类别或矩阵轴。')
            d['axes'][key]['limits']=o[old]
    if 'axes' in d and 'x' in d['axes']:
        if 'rotation' in o: d['axes']['x']['rotation']=o['rotation']
        if 'xtick_rotation' in o: d['axes']['x']['rotation']=o['xtick_rotation']
    if k=='bubble':
        put('bubble','max_area','max_marker_area')
        for new,old in [('enabled','size_legend'),('values','size_legend_values'),('position','size_legend_loc'),('title','size_label'),('format','size_legend_format')]: put('size_legend',new,old)
    if k=='pareto': put('pareto','connect_front','connect_front')
    if k=='surface': put('surface','elev','elev'); put('surface','azim','azim')
    if k=='network': put('network','node_size','node_size')
    if k=='donut': put('donut','center_label','center_label')
    _merge(d,cfg.get('display',{}))
    _validate_display(d,cfg)
    return d
