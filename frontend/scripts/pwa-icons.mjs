// Dependency-free PNG rendition of the existing WariMara mark.
import {writeFileSync} from 'node:fs'
import {deflateSync} from 'node:zlib'
function crc32(b){let c=0xffffffff;for(const v of b){c^=v;for(let i=0;i<8;i++)c=(c>>>1)^((c&1)?0xedb88320:0)}return (c^0xffffffff)>>>0}
function chunk(name,data){const type=Buffer.from(name),length=Buffer.alloc(4),crc=Buffer.alloc(4);length.writeUInt32BE(data.length);crc.writeUInt32BE(crc32(Buffer.concat([type,data])));return Buffer.concat([length,type,data,crc])}
function distance(x,y,a,b,c,d){const t=Math.min(1,Math.max(0,((x-a)*(c-a)+(y-b)*(d-b))/((c-a)**2+(d-b)**2)));return Math.hypot(x-a-t*(c-a),y-b-t*(d-b))}
for(const [size,mask] of [[192,false],[512,false],[512,true]]){
 const raw=Buffer.alloc(size*(size*3+1));const scale=mask ? 0.76 : 1
 for(let y=0;y<size;y++)for(let x=0;x<size;x++){const px=((x+.5)*64/size-32)/scale+32,py=((y+.5)*64/size-32)/scale+32;let color=[6,78,59];if(Math.min(distance(px,py,11,19,21,44),distance(px,py,21,44,32,25))<=4)color=[255,255,255];if(Math.min(distance(px,py,32,25,43,44),distance(px,py,43,44,53,19))<=4)color=[255,195,40];if(Math.hypot(px-53,py-19)<=4)color=[54,229,162];const off=y*(size*3+1)+1+x*3;raw.set(color,off)}
 const h=Buffer.alloc(13);h.writeUInt32BE(size);h.writeUInt32BE(size,4);h[8]=8;h[9]=2
 writeFileSync(new URL('../public/pwa-icon-'+size+(mask?'-maskable':'')+'.png',import.meta.url),Buffer.concat([Buffer.from([137,80,78,71,13,10,26,10]),chunk('IHDR',h),chunk('IDAT',deflateSync(raw)),chunk('IEND',Buffer.alloc(0))]))
}
