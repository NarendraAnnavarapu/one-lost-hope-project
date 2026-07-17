/* ===========================================
      PREMIUM BACKGROUND
=========================================== */

// 200 Random Stars

const stars = document.getElementById("stars");

for(let i=0;i<200;i++){

    const star=document.createElement("span");

    star.className="star";

    star.style.left=Math.random()*100+"%";

    star.style.top=Math.random()*100+"%";

    star.style.width=(Math.random()*3+1)+"px";

    star.style.height=star.style.width;

    star.style.animationDelay=Math.random()*5+"s";

    stars.appendChild(star);

}

// Fireflies

const space=document.querySelector(".space");

for(let i=0;i<25;i++){

    const fire=document.createElement("div");

    fire.className="firefly";

    fire.style.left=Math.random()*100+"%";

    fire.style.top=Math.random()*100+"%";

    fire.style.animationDelay=Math.random()*10+"s";

    space.appendChild(fire);

}

// Mouse Parallax

document.addEventListener("mousemove",(e)=>{

const x=e.clientX/window.innerWidth;

const y=e.clientY/window.innerHeight;

const moon=document.querySelector(".moon");

const aurora=document.querySelector(".aurora");

if(moon){

moon.style.transform=

`translate(${x*20}px,${y*20}px)`;

}

if(aurora){

aurora.style.transform=

`translate(${x*40}px,${y*40}px)`;

}

});