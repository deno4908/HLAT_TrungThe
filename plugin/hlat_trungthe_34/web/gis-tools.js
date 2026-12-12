/* Nhận diện nhà nguồn khi nhấp bản đồ. Giữ tên tệp cho các bản xuất HLAT. */
'use strict';
(() => {
  const app=window.hlatApp,map=window.hlatMap,$=id=>document.getElementById(id);
  if(!app||!map)return;
  const available=Boolean(HLAT_DATA.source)&&location.protocol!=='file:';
  const fmt=n=>Number(n).toLocaleString('vi-VN',{maximumFractionDigits:2});
  const node=(tag,text)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;return n;};
  const choices=node('div');choices.id='click-matches';$('detail-values').after(choices);
  let pickEpoch=0;
  // Bỏ kết quả nhận diện cũ khi đổi bộ lọc, chọn nhà khác hoặc đóng chi tiết.
  for(const event of ['hlat:render','hlat:busy','hlat:select','hlat:close-detail'])
    window.addEventListener(event,()=>{pickEpoch++;choices.replaceChildren();});
  map.on('click',async e=>{
    if(!available||app.getState().busy||map.getZoom()<16)return;
    const turn=++pickEpoch;$('status').textContent='Đang nhận diện nhà tại vị trí nhấp…';
    try{
      await app.ready();
      if(turn!==pickEpoch)return;
      const center=map.latLngToContainerPoint(e.latlng),near=map.containerPointToLatLng(center.add([6,0]));
      const tolerance=Math.min(15,e.latlng.distanceTo(near));
      const result=await app.rpc('identify',{coordinates:[e.latlng.lng,e.latlng.lat],tolerance,args:app.current().args});
      if(turn!==pickEpoch)return;
      if(!result.features.length){$('status').textContent='Không có nhà nguồn tại vị trí này trong phạm vi đang lọc.';return;}
      app.showSource(result.features[0],false);choices.replaceChildren();
      if(result.features.length>1){
        choices.append(node('p','Có nhiều nhà gần vị trí nhấp; chọn FID để xem:'));
        for(const f of result.features){const b=node('button','FID '+f.properties.source_fid);b.onclick=()=>app.showSource(f,false);choices.append(b);}
      }
      $('status').textContent='Đã nhận diện nhà FID '+result.features[0].properties.source_fid+
        (result.features[0].click_distance_m>1e-6?' · Gần vị trí nhấp '+fmt(result.features[0].click_distance_m)+' m':'');
    }catch(error){if(turn===pickEpoch)$('status').textContent=error.message;}
  });
  window.hlatHouseQuery={available};
})();
