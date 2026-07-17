const photo = document.getElementById("photo");

const preview = document.getElementById("previewImage");

photo.addEventListener("change", function(){

    const file = this.files[0];

    if(file){

        preview.src = URL.createObjectURL(file);

    }

});