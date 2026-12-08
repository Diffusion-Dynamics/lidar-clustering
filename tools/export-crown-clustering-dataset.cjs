'use strict';
// Export the parish canopy-cell grid, baseline crowns and sampled points as plain CSV
// for external crown-segmentation experiments. Reads only the packaged viewer assets.
// node --max-old-space-size=6144 scripts/export-crown-clustering-dataset.cjs OUT_FOLDER
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),zlib=require('node:zlib'),crypto=require('node:crypto');
const out=path.resolve(process.argv[2]||'exports/crown-clustering-sidequest');
const data=path.resolve(__dirname,'../docs/aldeia-da-mata/data');
const VILLAGE=[34250,-40750,35250,-39750];// The archived 1 km village prototype square (EPSG:3763).

function load(file){const c={window:{}};vm.runInNewContext(fs.readFileSync(file,'utf8'),c);return c.window;}
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const index=load(path.join(data,'vegetation-parish-index.js')).ALDEIA_PARISH_VEGETATION;
const meta=load(path.join(data,'metadata.js')).ALDEIA_DATA;
const ov=load(path.join(data,'vegetation-parish-overview.js')).ALDEIA_VEGETATION_OVERVIEW;
if(ov.version!==index.version)throw Error('Overview/index version mismatch');
const ovRaw=zlib.gunzipSync(Buffer.from(ov.payload,'base64'));
if(sha(ovRaw)!==index.overviewSha256)throw Error('Overview checksum mismatch');
const overview=new Float32Array(ovRaw.buffer,ovRaw.byteOffset,ovRaw.byteLength/4);

const [bx0,by0,bx1,by1]=index.bounds,width=bx1-bx0,height=by1-by0;
fs.mkdirSync(path.join(out,'data'),{recursive:true});fs.mkdirSync(path.join(out,'subset-village-1km'),{recursive:true});
const work=path.join(out,'.work');fs.mkdirSync(work,{recursive:true});

class Csv{constructor(file,header){this.fd=fs.openSync(file,'w');this.buf=[];this.size=0;this.rows=0;this.write(header);this.rows=0;}
  write(line){this.buf.push(line);this.size+=line.length+1;this.rows++;if(this.size>4e6)this.flush();}
  flush(){fs.writeSync(this.fd,this.buf.join('\n')+'\n');this.buf=[];this.size=0;}
  close(){if(this.buf.length)this.flush();fs.closeSync(this.fd);}}
const f2=v=>v.toFixed(2),f4=v=>v===-2?'':v.toFixed(4);
const inVillage=(x,y)=>x>=VILLAGE[0]&&x<VILLAGE[2]&&y>=VILLAGE[1]&&y<VILLAGE[3];
const cellHeader='cell_col,cell_row,x,y,z,height_m,ndvi_proxy,baseline_crown_id';
const pointHeader='x,y,z,height_m,ndvi_proxy,baseline_crown_id';
const cells=new Csv(path.join(out,'data/canopy_cells.csv'),cellHeader),vcells=new Csv(path.join(out,'subset-village-1km/canopy_cells.csv'),cellHeader);
const pts=new Csv(path.join(out,'data/points_sample.csv'),pointHeader),vpts=new Csv(path.join(out,'subset-village-1km/points_sample.csv'),pointHeader);

// Full-grid rasters for the Python GeoTIFF step: top-left origin, 1 m cells, row = north to south.
const chm=new Float32Array(width*height).fill(NaN),labels=new Int32Array(width*height),ndviGrid=new Float32Array(width*height).fill(NaN);
const cellCounts=new Uint32Array(index.candidateCount+1);let totalCells=0,totalPoints=0,duplicates=0;
const tiles=Object.values(index.tiles).sort((a,b)=>a.id.localeCompare(b.id));
for(const [n,t] of tiles.entries()){
  const w=load(path.join(data,'vegetation-parish',t.id+'.js')).ALDEIA_VEGETATION_TILES[t.id];
  if(w.version!==index.version)throw Error('Tile version mismatch '+t.id);
  const raw=zlib.gunzipSync(Buffer.from(w.payload,'base64'));if(sha(raw)!==t.sha256)throw Error('Tile checksum mismatch '+t.id);
  const head=new Uint32Array(raw.buffer,raw.byteOffset,2),nc=head[0],np=head[1];
  if(nc!==t.canopyCount||np!==t.pointCount)throw Error('Tile count mismatch '+t.id);
  const f=new Float32Array(raw.buffer,raw.byteOffset+8,(nc+np)*7);
  for(let i=0;i<nc;i++){
    const p=i*7,x=f[p],y=f[p+1],col=Math.floor(x-bx0),row=Math.floor(by1-y),cell=row*width+col,id=f[p+4];
    if(col<0||row<0||col>=width||row>=height)throw Error('Cell outside bounds');
    if(!Number.isNaN(chm[cell]))duplicates++;
    chm[cell]=f[p+3];labels[cell]=id;if(f[p+5]!==-2)ndviGrid[cell]=f[p+5];cellCounts[id]++;totalCells++;
    const line=`${col},${row},${f2(x)},${f2(y)},${f2(f[p+2])},${f2(f[p+3])},${f4(f[p+5])},${id}`;
    cells.write(line);if(inVillage(x,y))vcells.write(line);
  }
  for(let i=nc;i<nc+np;i++){
    const p=i*7,x=f[p],y=f[p+1],line=`${f2(x)},${f2(y)},${f2(f[p+2])},${f2(f[p+3])},${f4(f[p+5])},${f[p+4]}`;
    pts.write(line);if(inVillage(x,y))vpts.write(line);totalPoints++;
  }
  if(n%100===0)console.log('tile',n+1,'/',tiles.length);
}
for(const c of [cells,vcells,pts,vpts])c.close();
if(duplicates)throw Error(duplicates+' duplicate canopy cells');
if(totalCells!==index.canopyCount||totalPoints!==index.pointCount)throw Error('Total count mismatch');

const crownHeader='crown_id,treetop_x,treetop_y,treetop_z,height_m,area_m2,median_ndvi_proxy,valid_ndvi_cells,flag_sparse,flag_touching,flag_edge';
const crowns=new Csv(path.join(out,'data/crowns_baseline.csv'),crownHeader),vcrowns=new Csv(path.join(out,'subset-village-1km/crowns_baseline.csv'),crownHeader);
for(let id=1;id<=index.candidateCount;id++){
  const o=(id-1)*8,flags=overview[o+7];
  if(overview[o+4]!==cellCounts[id])throw Error('Crown area/cell count mismatch '+id);
  const line=`${id},${f2(overview[o])},${f2(overview[o+1])},${f2(overview[o+2])},${f2(overview[o+3])},${overview[o+4]},${f4(overview[o+5])},${overview[o+6]},${flags&1?1:0},${flags&2?1:0},${flags&4?1:0}`;
  crowns.write(line);if(inVillage(overview[o],overview[o+1]))vcrowns.write(line);
}
crowns.close();vcrowns.close();

fs.writeFileSync(path.join(work,'chm.f32'),Buffer.from(chm.buffer));
fs.writeFileSync(path.join(work,'labels.i32'),Buffer.from(labels.buffer));
fs.writeFileSync(path.join(work,'ndvi.f32'),Buffer.from(ndviGrid.buffer));
const boundary={type:'FeatureCollection',name:'aldeia_da_mata_caop2025',crs:{type:'name',properties:{name:'urn:ogc:def:crs:EPSG::3763'}},features:[{type:'Feature',properties:{name:'Aldeia da Mata (CAOP2025)',source:meta.boundarySource||'CAOP2025'},geometry:{type:'MultiPolygon',coordinates:meta.projectedBoundary}}]};
fs.writeFileSync(path.join(out,'data/parish_boundary_epsg3763.geojson'),JSON.stringify(boundary));
const summary={version:index.version,bounds:index.bounds,width,height,villageBounds:VILLAGE,canopyCells:totalCells,points:totalPoints,crowns:index.candidateCount,
  rows:{canopy_cells:cells.rows,points_sample:pts.rows,crowns_baseline:crowns.rows,village_canopy_cells:vcells.rows,village_points_sample:vpts.rows,village_crowns_baseline:vcrowns.rows},
  unlabelledCells:cellCounts[0]};
fs.writeFileSync(path.join(work,'summary.json'),JSON.stringify(summary,null,2));
console.log(JSON.stringify(summary,null,2));
