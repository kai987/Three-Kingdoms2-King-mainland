// One seven-by-twelve cun template. Project the long direction along the
// brow and the short direction across it using the study's foreshortening.
'use strict';
const width=7,length=12,front=4,back=3;
const drop=(four,rear)=>four*(rear?back:front)/front;
function project(b,side,t){
 const across=t*width/2,along=side*length/2-(side>0?.72*t*t:0);
 const incline=Math.sin(2*Math.PI/180)*b.drop/front;
 return b.c.map((v,k)=>v+along*(b.a[k]*2/length+(k?incline:0))+
   across*b.u[k]*2/width*(side<0?b.farScale??1:1));
}
const rim=(b,side)=>[-1,1].map(t=>project(b,side,t));
// At a grazing angle equal intervals in the template can project onto the
// same pixel. Find the point on the rounded front whose image has the
// requested x. Keeping the y on that same curve prevents floating knots.
function attachment(b,side,t){
 if(side<0)return project(b,side,t);
 const u=b.u[0],d=.72*b.a[0]*2/length;
 const delta=u*t-d;
 return project(b,side,2*delta/(u+Math.sqrt(u*u-4*d*delta)));
}
function layout(b){
 const corners=[...rim(b,1),...rim(b,-1).reverse()];
 return {corners,frontMid:project(b,1,0),rearMid:project(b,-1,0)};
}
module.exports={drop,project,attachment,rim,layout};
