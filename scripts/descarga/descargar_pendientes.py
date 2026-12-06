#!/usr/bin/env python3
"""Reintentar capas ArcGIS oficiales. Sin cuentas ni credenciales.

Ejemplo:
  python descargar_pendientes.py --fuente minem
  python descargar_pendientes.py --fuente ana --capa-ana URL_OFICIAL_DE_LA_CAPA

Para ANA: abrir primero el directorio oficial, resolver la capa de unidades
hidrográficas y pasar URL terminada en MapServer/ID o FeatureServer/ID.
No se asumen nombres de campos ni un layer ID nacional que no se verificó.
Dependencias GIS: geopandas, pyogrio, shapely; transferencia: requests.
El programa NO calcula indicadores, NO registra usuarios y NO elude CAPTCHA.
"""
import argparse,datetime,hashlib,json,pathlib,sys
import requests
ROOT=pathlib.Path(__file__).resolve().parents[2]/'datos'  # <repo>/datos
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--fuente',choices=['minem','ana'],required=True);p.add_argument('--capa-ana');p.add_argument('--datos',type=pathlib.Path,default=ROOT);a=p.parse_args()
if a.fuente=='ana' and not a.capa_ana:p.error('Identifique la capa en https://geosnirh.ana.gob.pe/server/rest/services/ y proporcione --capa-ana; no hay ID nacional confirmado.')
url=a.capa_ana if a.fuente=='ana' else 'https://geoportal.minem.gob.pe/minem/rest/services/WMS/DGE_GENERACION_ELECTRICA/MapServer/0'
if a.fuente=='ana' and not url.startswith('https://geosnirh.ana.gob.pe/'):p.error('La capa ANA debe proceder del dominio oficial verificado geosnirh.ana.gob.pe')
url=url.rstrip('/');session=requests.Session();session.headers['User-Agent']='myt-casos/1.0'
def get_json(endpoint,params):
 with session.get(endpoint,params=params,stream=True,timeout=(15,90)) as r:
  r.raise_for_status();length=int(r.headers.get('Content-Length',0))
  if length>5_000_000_000:raise RuntimeError(f'Archivo de {length} bytes >5 GB: detener y pedir confirmación antes de descargar.')
  # Feature/metadata request only; cap each response at 50 MB to avoid unbounded transfer.
  parts=[];n=0
  for b in r.iter_content(1024*1024):
   n+=len(b)
   if n>50_000_000:raise RuntimeError('Respuesta GIS >50 MB; reducir lote. No continuar transferencia.')
   parts.append(b)
 j=json.loads(b''.join(parts))
 if 'error' in j:raise RuntimeError(json.dumps(j['error'],ensure_ascii=False))
 return j
meta=get_json(url,{'f':'json'})
if not meta.get('geometryType'):raise RuntimeError('No es una capa geográfica; revisar URL oficial.')
import geopandas as gpd
mask=gpd.read_file(a.datos/'crudos/limites/ambito_hydrobasins.gpkg',layer='maranon').to_crs(4326);bounds=','.join(str(x) for x in mask.total_bounds)
query={'where':'1=1','geometry':bounds,'geometryType':'esriGeometryEnvelope','inSR':4326,'spatialRel':'esriSpatialRelIntersects','returnIdsOnly':'true','f':'json'}
ids=get_json(url+'/query',query).get('objectIds') or [];features=[]
for i in range(0,len(ids),250):
 j=get_json(url+'/query',{'objectIds':','.join(map(str,ids[i:i+250])),'outFields':'*','outSR':4326,'f':'geojson'})
 if j.get('exceededTransferLimit'):raise RuntimeError('Lote truncado: reducir tamaño antes de guardar como completo.')
 features.extend(j.get('features',[]))
if len(features)!=len(ids):raise RuntimeError(f'Conteo incompleto: {len(features)} de {len(ids)}; no se marca como completo.')
folder=a.datos/'crudos'/('centrales' if a.fuente=='minem' else 'limites');folder.mkdir(parents=True,exist_ok=True)
stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ');prefix=a.fuente+'_'+stamp
(folder/(prefix+'_metadata.json')).write_text(json.dumps(meta,ensure_ascii=False,indent=2))
if not features:raise RuntimeError('Consulta devolvió cero objetos: revisar cobertura y servicio; no confundir con ausencia de centrales/unidades.')
df=gpd.GeoDataFrame.from_features(features,crs=4326);df=gpd.clip(df,mask);out=folder/(prefix+'_ambito.gpkg');df.to_file(out,driver='GPKG')
license='Open Data Commons Attribution (ODC-By), ficha MINEM' if a.fuente=='minem' else 'NO ENCONTRADA; verificar metadatos ANA antes de publicación'
records=[]
for f in [folder/(prefix+'_metadata.json'),out]:
 h=hashlib.sha256(f.read_bytes()).hexdigest();records.append(dict(ruta=str(f.relative_to(a.datos)),url=url,fecha_descarga=datetime.datetime.now(datetime.timezone.utc).isoformat(),sha256=h,bytes=f.stat().st_size,licencia=license,cita_sugerida=f'{a.fuente.upper()}, servicio oficial {url}; consulta {stamp}',tipo='recorte ArcGIS' if f==out else 'metadatos',procedimiento='Consulta por IDs en envolvente, paginación y recorte con máscara HydroBASINS provisional'))
# Separate append file: preserve the original research manifest and its cutoff.
(folder/(prefix+'_MANIFIESTO_adicional.json')).write_text(json.dumps(records,ensure_ascii=False,indent=2));print(f'{len(df)} objetos; revisar licencia, fecha y posición de las barreras antes de usar: {out}')
