/* Original pixel scenery. The room is static, all seats and their states come from live data. */
window.Room = (() => {
  const {r,p,g,box,bh}=Pixel;
  const line='#513c43', shadow='#935c4c', honey='#e89f5f', pale='#fff2bd', oak='#ba734e';
  const wood=(x,y,w,h,c)=>bh(x,y,w,h,c,1,line);
  const shade=(x,y,w,h)=>'<g opacity=".24">'+box(x,y,w,h,shadow,Math.min(3,Math.floor(h/2)))+'</g>';
  const plant=(x,y,scale=1)=>{
    const pot=p('M-10 -11H10v5H8v6H-8v-6h-2z',line)+r(-9,-10,18,3,'#ffd38e')+r(-7,-7,14,6,'#ec8657')+r(-6,-6,3,4,'#ffb974')+r(4,-7,3,6,'#c5624d');
    let leaves=r(-1,-26,2,17,'#3f6b48');
    for(const [a,b,d] of [[-1,-26,0],[-9,-20,-1],[8,-17,1],[-7,-13,-1],[6,-24,1],[0,-16,0]]){
      const fill=b<-23?'#57a96a':d<=0?'#88c85d':'#459565';
      leaves+=g(a,b,p('M-5 0v-4h2v-2h5v1h2v2h1v6H3v2h-6V3h-2z','#345c46')
       +box(-4,-4,8,7,fill,2)+r(-2,-5,4,2,fill)+r(-3,-2,2,3,'#b4dc66')+r(-2,-4,3,2,'#b4dc66')+r(-2,3,4,1,'#41895c'));
    }
    return '<g transform="translate('+x+' '+y+') scale('+scale+')">'+shade(-10,-2,22,4)+leaves+pot+'</g>';
  };
  function windowWall(x){
    let s=shade(0,4,124,61)+wood(0,0,124,60,honey)+r(2,1,120,3,'#ffd08b')+r(3,4,118,52,line)+r(4,5,116,50,'#89d4ea')+r(4,19,116,36,'#9ee1ec')+r(4,32,116,23,'#c2eee4');
    for(const [i,j] of [[-4,12],[38,18],[77,8]]){
      s+=g(i+11,j,p('M0 7h3V5h4V2h4V0h8v2h3v3h6v2h4v3H0z','#fffce0')+r(4,10,21,1,'#dcf4f2'));
    }
    const colors=['#7cb9cb','#91cbd2','#acd8d5','#87c4d3'];
    for(let i=0;i<12;i++){
      const xx=4+i*10,h=7+((i*17+x*5)%21),c=colors[(i+x)%4];
      s+=r(xx,55-h,Math.min(10,119-xx),h,c)+r(xx+2,53-h,4,2,c);
      for(let j=1;j<h/4;j++)s+=r(xx+2,53-h+4*j,2,2,'#ccece5')+r(xx+6,53-h+4*j,2,2,'#ccece5');
    }
    for(let i=0;i<14;i++){
      const yy=45+Math.floor(Math.sin(i+x)*4);
      s+=box(4+i*8,yy,12,55-yy,'#659e77',3)+box(4+i*8,yy+1,11,53-yy,'#91c976',2)+r(6+i*8,yy+1,6,2,'#c4db72');
    }
    s+='<g opacity=".27">'+p('M22 5h7L6 46H4v-8zM36 5h19L28 55H9zM100 5h8L81 55H73z','#ffffff')+'</g>';
    for(const i of [40,80])s+=r(i,4,4,52,line)+r(i+1,5,2,50,'#ffe5a4');
    s+=r(3,22,118,3,line)+r(3,23,118,1,'#ffe1a2')+wood(-3,56,130,6,'#ce8b57')+r(-2,57,128,2,'#ffdb8f');
    return g(x,4,s);
  }
  function cabinet(x,y){
    let s=shade(-3,2,49,52)+wood(0,0,42,54,oak)+r(1,2,40,50,honey)+r(3,3,36,46,'#70494a');
    const colors=['#80b5bb','#f79969','#d0b6dc','#efd07a','#70aa82','#f2e0bf'];
    for(let i=0;i<3;i++){
      const yy=17+i*16;
      s+=r(3,yy,36,2,line)+r(3,yy,36,1,'#e39a5a');
      for(let j=0;j<7;j++){
        const h=8+(j*3+i*7)%5;
        s+=r(4+j*5,yy-h,4,h,colors[(j+2*i)%6])+r(4+j*5,yy-h+2,4,1,'#fff0c6')+r(4+j*5,yy-2,4,1,'#7b635a');
      }
      if(!i)s+=wood(20,yy-11,18,11,'#eee4bf')+r(23,yy-8,11,4,'#fcf5dd')+r(27,yy-7,4,1,line);
    }
    s+=wood(-1,-3,44,5,honey)+r(0,-2,42,2,'#ffda88');
    return g(x,y,s)+plant(x+13,y-3,.8)+g(x+24,y-13,wood(0,0,13,10,'#96c2ac')+r(2,2,9,5,'#fff1c9')+r(6,3,2,3,'#e87960'));
  }
  function clock(){
    let s=box(-12,-12,24,24,line,5)+box(-10,-10,20,20,'#ffb36c',4)+box(-8,-8,16,16,'#fff5cb',3);
    for(const [x,y] of [[-1,-7],[-1,6],[6,-1],[-7,-1]])s+=r(x,y,2,2,shadow);
    return g(0,19,s+r(0,-5,1,6,line)+r(1,0,2,2,line)+r(3,2,2,1,line)+r(-1,-1,2,2,'#eb7452'));
  }
  function lamp(x,y){
    return g(x,y,r(-1,-30,2,31,line)+wood(-4,0,8,4,oak)+box(-8,3,16,6,line)+wood(-12,8,24,5,'#ffc857')+r(-7,4,14,4,'#f0a346')+r(-5,5,3,3,'#fff392')+r(-9,9,18,2,'#ffd959')+r(-5,13,10,2,'#fff7bd')+r(-3,15,6,2,'#ffda83'));
  }
  function carpet(){
    let s=shade(-1,2,79,32)+box(0,0,77,32,'#497574',6)+box(1,1,75,30,'#79b6a3',6)+box(4,4,69,24,'#c2d9ae',4)+box(6,6,65,20,'#79b6a3',4);
    for(let x of [11,25,39,53,66])s+=r(x-1,13,2,6,'#95c9ad')+r(x-3,15,6,2,'#95c9ad');
    return s;
  }
  function couch(){
    return g(6,246,carpet()+wood(1,-13,54,28,'#3e7d76')+bh(3,-12,50,21,'#619b87',4,line)+box(4,-11,22,14,'#8fc69f',2)+box(28,-11,24,14,'#8fc69f',2)+wood(4,3,46,8,'#7cb69a')+r(6,4,42,2,'#abd59d')+bh(0,-2,9,16,'#609c8d',2,line)+bh(47,-2,9,16,'#609c8d',2,line)+r(2,14,4,2,line)+r(49,14,4,2,line)+g(10,-6,wood(0,0,11,10,'#ffbe4e')+r(4,2,2,6,pale)+r(2,4,6,2,pale)))+plant(13,289,1.05);
  }
  function notice(){
    let s=wood(0,0,51,29,'#f3b764')+r(2,2,47,25,'#b97d52')+r(3,3,45,23,'#d49860');
    for(const [x,y,w,h,c] of [[6,6,12,14,'#fff4cd'],[21,9,10,12,'#a5e0da'],[33,5,13,11,'#ffdb78']]){
      s+=r(x+1,y+2,w,h,'#b47a51')+r(x,y,w,h,c)+r(x+5,y-1,2,2,'#bc4941')+r(x+2,y+4,w-4,1,'#ae966c')+r(x+2,y+7,w-6,1,'#ae966c');
    }
    return s;
  }
  const svg=(key,view,content,extra='')=>Pixel.sprite(key,view,'scenic',()=>
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="'+view+'" '+extra+' shape-rendering="crispEdges">'+content+'</svg>');
  const scale=(x,y,k,body)=>g(x,y,'<g transform="scale('+k+')">'+body+'</g>');
  function wall(right){
    let s=r(0,0,400,67,right?'#cebde3':'#a5d4cf')+r(0,0,400,3,right?'#bbabd6':'#83c4bd');
    for(let x=2;x<400;x+=12)s+=r(x,3,1,60,right?'#c6b5dc':'#99cfc7');
    s+=r(0,59,400,8,line)+r(0,60,400,6,oak)+r(0,60,400,2,'#ffdb95')+r(0,63,400,1,'#d68b52');
    if(right){
      s+=scale(278,0,.85,windowWall(0))+plant(359,54,.65)+scale(26,16,.76,notice())+
        scale(77,13,.60,cabinet(0,22))+lamp(109,8);
    }else{
      s+=scale(17,0,.85,windowWall(0))+plant(38,54,.66)+scale(335,16,.76,notice())+
        scale(294,13,.60,cabinet(0,22))+lamp(282,8);
    }
    for(const x of [4,11,389,395]){
      const h=x%4+8;
      s+=r(x,0,1,h+2,'#376846');
      for(let y=0;y<h;y+=4)s+=box(x+(y%8===0?-4:0),y,5,5,y%8?'#4d9463':'#6baf5c');
    }
    return svg('wall'+right,'0 0 400 68',s,'preserveAspectRatio="none"');
  }
  function bottom(right){
    const furniture=right?g(0,0,cabinet(0,0)):g(0,-246,couch());
    const onLeft=right?plant(19,85,1.2)+plant(37,88,.72):g(6,54,furniture);
    const onRight=right?g(339,30,furniture)+plant(382,84,.87):plant(383,85,1.31)+plant(364,86,.77);
    return svg('base'+right,'0 0 400 91',onLeft+onRight);
  }
  function partition(){
    return svg('divider','0 0 34 54',g(17,-2,clock())+plant(17,53,.8));
  }
  return {wall,bottom,partition};
})();
