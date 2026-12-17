/* Hand-drawn on a small integer grid. All sprite inputs are local palette indices. */
window.Pixel = (() => {
  const ink='#302839', paper='#fff4d9';
  const r=(x,y,w,h,c)=>'<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" fill="'+c+'"/>';
  const p=(d,c)=>'<path d="'+d+'" fill="'+c+'"/>';
  const g=(x,y,s,attr='')=>'<g transform="translate('+x+' '+y+')" '+attr+'>'+s+'</g>';
  const box=(x,y,w,h,c,k=1)=>r(x+k,y,w-2*k,h,c)+r(x,y+k,w,h-2*k,c);
  const bh=(x,y,w,h,c,k=1,b=ink)=>box(x,y,w,h,b,k)+box(x+1,y+1,w-2,h-2,c,k);
  const svg=(viewBox,content,cls='')=>'<svg class="'+cls+'" aria-hidden="true" viewBox="'+viewBox+'" xmlns="http://www.w3.org/2000/svg" shape-rendering="crispEdges">'+content+'</svg>';
  const crown=()=>p('M0 1h3v2h2v2h1V3h1V1h1V0h3v2h1v2h2V3h1V1h3v6h-1v4H1V7H0z',ink)+p('M1 2h1v2h2v2h3V4h1V2h2v2h1v2h4V4h1V2h1v4h-1v3H2V6H1z','#ffbc21')+r(2,9,14,1,'#d1771a')+r(2,6,2,3,'#ffed68')+r(7,7,4,2,'#fff483')+r(8,6,2,3,'#ff7351')+r(13,7,2,1,'#ffea7f');
  const palettes=[
    ['#ffa33f','#dd6739','#ffca59','#5093ec'], // cat
    ['#f1f7fc','#94b6db','#ffffff','#24bca8'], // bot
    ['#f6ebd5','#cf9e85','#fffdee','#ed7175'], // rabbit
    ['#995847','#723b38','#c47651','#f1973a'], // bear
    ['#8dd568','#56a460','#bbec74','#3186a5'], // frog
    ['#fdf5db','#bcbcd0','#ffffff','#e27d3c'], // panda
    ['#6589be','#3d527c','#8caac8','#fa655c'], // penguin
    ['#ee8752','#ce5334','#ffa364','#6d93d8'], // fox
    ['#b5a6e9','#816fb6','#cfc5f8','#ca6095'], // lavender cat
    ['#e7b674','#bd7951','#ffd994','#60b478']  // spaniel
  ];
  function head(kind,chief=false){
    const [base,shade,light]=palettes[kind];
    const pair=(a)=>a+'<g transform="translate(32 0) scale(-1 1)">'+a+'</g>';
    const cat=[0,7,8].includes(kind), dark='#3a3341';
    let ear='',front='', snout='',eyes='',trim='';
    if(cat){
      ear=pair(p('M3 14V5h1V3h4v1h2v2h2v2h1v6z',ink)+p('M4 13V6h1V4h2v1h2v2h2v2h1v4z',base)+r(5,6,2,5,'#ff9587')+r(7,8,2,4,'#ff8979'));
      front=pair(r(4,15,3,2,shade)+r(3,19,3,2,shade));
      if(kind!==7)front+=r(11,9,2,3,shade)+r(15,8,2,5,shade)+r(19,9,2,3,shade);
      else front+=pair(p('M4 19h3v2h4v2h5v4H9v-1H6v-2H4z',paper)+r(4,11,3,2,shade));
    } else if(kind===2){
      ear=pair(bh(6,0,7,16,base,2)+box(8,3,3,10,'#f5a2a2'));
    } else if(kind===4){
      ear=pair(bh(4,5,10,11,base,3)+r(7,6,4,1,light));
      front=pair(box(5,7,8,10,base,2)+box(6,8,6,6,'#fdfadf',1)+r(8,9,3,4,ink)+r(9,9,1,1,'white'));
    } else if(kind===1){
      ear=bh(12,3,8,7,'#73bdd5',2)+r(15,2,2,4,ink)+bh(14,0,4,4,'#fc6954');
    } else if(kind!==6) {
      ear=pair(bh(3,5,9,10,kind===5?dark:shade,2)+box(5,7,5,6,kind===5?'#615361':'#eeab82'));
    }
    let face=p('M2 15h1v-3h2v-2h2V9h3V8h12v1h3v1h2v2h2v3h1v8h-2v3h-3v2H7v-2H4v-3H2z',ink)
      +p('M3 15h1v-2h2v-2h2v-1h3V9h10v1h3v1h2v2h2v2h1v7h-2v3h-3v2H8v-2H5v-3H3z',shade)
      +p('M3 16h1v-3h2v-2h2v-1h3V9h10v1h3v1h2v2h2v3h1v5h-2v2h-2v2H7v-2H5v-2H3z',base)
      +r(8,10,7,1,light)+r(6,11,3,1,light);
    if(cat)face+=pair(r(4,11,4,4,base)+r(5,10,3,2,base));
    if(kind===2)face+=pair(r(7,10,5,4,base));
    if(kind===9)front=pair(bh(1,10,7,15,'#9c543b',2)+r(3,12,3,6,'#c97545')+r(5,21,2,2,'#754336'));
    if(kind===5)front+=pair(box(6,14,8,8,dark,2));
    if(kind===6)front+=box(5,15,22,11,paper,3)+pair(box(7,13,8,10,paper,2));
    let cheeks=pair(r(6,21,4,2,kind===4?'#fe9c78':'#ff9383'));
    eyes=pair(box(9,16,3,5,ink)+r(10,16,1,1,'#fffdf8'));
    let shut=pair(r(9,19,4,1,ink)+r(9,18,1,1,ink));
    if(kind===5) eyes=pair(r(9,16,3,4,'#211b2d')+r(9,16,2,2,'#fff'));
    snout=box(11,20,10,5,'#fff0cd',1)+r(14,20,4,1,ink)+r(15,21,2,2,ink)+pair(r(13,23,2,1,ink));
    if(kind===6)snout=bh(12,20,8,4,'#ffb12e')+r(14,21,4,1,'#ffdf65');
    if(kind===2)snout=r(15,20,2,2,'#c85f67')+r(14,22,1,1,ink)+r(17,22,1,1,ink);
    if(kind===4){eyes=''; shut='';snout=box(8,21,16,5,'#f4edb2',2)+r(12,18,8,1,ink)+pair(r(11,17,1,1,ink)+r(14,15,1,1,ink))}
    if(kind===1){
      face=bh(2,8,28,20,shade,3)+box(3,9,26,16,base,2)+bh(0,14,4,9,'#6893b3')+bh(28,14,4,9,'#6893b3')
       +box(5,12,22,12,'#273653',3)+r(8,13,8,1,'#4f6485')+r(5,10,13,1,'white')+r(14,25,4,1,'#bdcce2');
      eyes=pair(box(9,15,3,6,'#6bffdc')+r(10,16,1,1,'white'));
      shut=pair(r(8,19,5,1,'#6bffdc'));
      snout=r(14,20,4,1,'#83e8de');cheeks=pair(r(7,20,2,1,'#ef9aa1'));
    }
    if(kind===3)trim=pair(bh(6,14,8,7,'#603e3e',1)+r(7,15,6,5,paper))+r(13,16,6,1,ink);
    if(kind===8 || kind===9)trim+=bh(20,8,8,5,kind===8?'#ffca52':'#8ce3bd')+r(22,10,4,1,paper);
    return ear+face+front+trim+cheeks+'<g class="eyes">'+eyes+'</g><g class="shut">'+shut+'</g>'+snout+(chief?g(7,-1,crown()):'');
  }
  function faceArt(k,main){
    return svg('-2 -2 36 36',bh(6,25,20,14,palettes[k][3],4)+r(13,29,6,6,paper)+g(0,-1,head(k,main)),'av');
  }
  function chair(k,chief,sitting){
    const [base,, ,shirt]=palettes[k];
    const seat=bh(5,17,24,24,chief?'#bf6148':'#52728b',3)+box(7,18,20,19,chief?'#f39760':'#74a5b3',2);
    const jacket=bh(6,26,22,14,shirt,3)+r(13,28,8,6,paper)+r(15,30,4,4,'#ed6e4e')+r(16,32,2,5,'#e05f48')+r(7,32,2,5,shirt);
    return seat+jacket+g(1,1,head(k,chief),'class="bob"');
  }
  function deskArt(k,chief,variant,active=false){
    const paw=bh(0,0,7,5,palettes[k][0],2)+r(2,1,3,1,paper);
    const foot=box(5,55,78,6,'#81492f',3)+r(9,52,7,8,ink)+r(68,52,7,8,ink)+r(10,52,4,6,'#bc6841')+r(69,52,4,6,'#bc6841');
    const top=p('M7 36H79v3h2v4h2v4h2v7H1v-7h2v-4h2v-4h2z',ink)
      +p('M8 37h70v3h2v4h2v4h2v4H2v-4h2v-4h2v-4h2z','#f7b85e')+r(7,39,72,4,'#ffda8a')+r(2,48,82,4,'#b86342')+r(3,47,80,1,'#fff09b')+r(8,50,14,1,'#d98047')+r(52,51,26,1,'#e58a4e')+r(17,52,50,5,ink)+r(18,53,48,3,'#925239');
    const key=bh(24,39,22,6,'#91a6be')+r(26,40,18,2,'#e6e4da')+r(31,43,8,1,paper);
    const crt=bh(53,38,13,6,'#455772')+r(55,42,9,1,'#a6abb3')+bh(45,22,28,19,'#53617c',2)+r(46,24,1,14,'#8492a2')+r(47,23,24,1,'#a3b8c8')+box(48,25,22,13,'#22364f')+r(67,39,3,1,'#8be4b6')
      +'<g class="lines">'+r(50,27,4,1,'#90ebdb')+r(55,27,8,1,'#f8c96b')+r(52,29,6,1,'#93bfff')+r(59,29,8,1,'#77ddb9')+r(52,31,4,1,'#ffaab5')+r(57,31,5,1,'#98ddd8')+r(50,33,10,1,'#b493e4')+r(50,35,2,1,'#9df5ca')+r(53,35,4,1,'#9df5ca')+'</g>';
    let prop=bh(10,36,8,8,'#fff0cf')+bh(7,37,5,5,'#f6d7ae')+r(11,36,6,2,'#865339')+r(14,39,3,3,'#ff7d55')+g(11,28,r(0,3,1,4,'#fff7dc')+r(1,1,1,3,'#fff7dc')+r(4,3,1,3,'#fff7dc'),'class="steam"');
    if(variant%3===1) prop=bh(9,38,10,6,'#eb8158')+bh(8,35,12,4,'#f8af76')+box(10,30,6,6,ink)+box(11,31,4,5,'#559453')+box(15,29,4,7,ink)+r(16,30,2,5,'#95c65b')+r(10,31,3,1,'#c6e97e');
    if(variant%3===2) prop=bh(7,40,14,5,'#e9674a')+r(8,41,10,2,paper)+bh(9,36,13,5,'#367c85')+r(13,37,8,2,paper)+bh(7,33,13,4,'#f8cf64');
    const split=foot.indexOf('/>',foot.indexOf('/>')+2)+2;
    const legs='<g opacity=".27">'+foot.slice(0,split)+'</g>'+foot.slice(split);
    const sitter=g(16,0,chair(k,chief));
    if(!active)return svg('0 -3 86 66',legs+sitter+top+key+g(22,36,paw)+g(36,36,paw)+crt+prop,'desk-art');

    // Compose a small filmstrip from shared vector layers. The compositor moves
    // one strip instead of repainting the monitor, hands, eyes and steam every tick.
    const layers={base:legs,open:awake(sitter),blink:sitter.replace('class="eyes"','display="none"'),
      keys:top+key,paw,screen:crt+prop};
    const defs=Object.entries(layers).map(([id,art])=>'<g id="'+id+'">'+art+'</g>').join('');
    const use=(id,x=0,y=0)=>'<use href="#'+id+'" x="'+x+'" y="'+y+'"/>';
    let strip='<defs>'+defs+'</defs>';
    for(let i=0;i<8;i++){
      const covered=4-Math.floor(i/2);
      strip+=g(i*86,0,use('base')+use(i===6?'blink':'open',0,i%4<2?0:1)+use('keys')+
        use('paw',22,36+i%2)+use('paw',36,37-i%2)+use('screen')+
        r(49,37-covered,20,covered,'#22364f'));
    }
    return svg('0 -3 688 66',strip);
  }
  // One vector image per local skin, shared by the tree, cards and dialogs.
  // No session strings enter the stylesheet. Keep the original viewBox for sizing.
  const sprites=new Map();
  const sheet=document.createElement('style');
  document.head.appendChild(sheet);
  function sprite(key,view,cls,draw){
    if(!sprites.has(key)){
      const name='officeSkin'+sprites.size;
      const url='data:image/svg+xml,'+encodeURIComponent(draw());
      sheet.sheet.insertRule('.'+name+'{background:url("'+url+'") center/100% 100% no-repeat}');
      sprites.set(key,svg(view,'',cls+' '+name));
    }
    return sprites.get(key);
  }
  const awake=art=>art.replaceAll('class="shut"','display="none"');
  function avatar(k,chief=false){
    return sprite('face'+k+chief,'-2 -2 36 36','av',()=>awake(faceArt(k,chief)));
  }
  function desk(k,chief,variant=0,mode='active'){
    const key='desk'+k+chief+variant+mode;
    if(mode==='active'){
      if(!sprites.has(key)){
        const name='officeSkin'+sprites.size;
        const url='data:image/svg+xml,'+encodeURIComponent(deskArt(k,chief,variant,true));
        sheet.sheet.insertRule('.'+name+'::before{background:url("'+url+'") left/100% 100% no-repeat}');
        sprites.set(key,'<span class="desk-art film '+name+'" aria-hidden="true"></span>');
      }
      return sprites.get(key);
    }
    return sprite(key,'0 -3 86 66','desk-art',()=>{
      const art=deskArt(k,chief,variant);
      return mode==='rest'?art.replaceAll(/class="(?:eyes|lines|steam)"/g,'display="none"'):awake(art);
    });
  }
  return {r,p,box,bh,g,svg,crown,avatar,desk,sprite,ink};
})();
