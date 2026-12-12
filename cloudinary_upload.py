import cloudinary
import cloudinary.uploader

from config import CLOUD_NAME, API_KEY, API_SECRET


# ==========================
# Cloudinary Config
# ==========================

cloudinary.config(

    cloud_name=CLOUD_NAME.strip(),

    api_key=API_KEY.strip(),

    api_secret=API_SECRET.strip()

)



# ==========================
# Upload Image
# ==========================

def upload_image(image_path):

    try:

        result = cloudinary.uploader.upload(

            image_path,

            resource_type="image"

        )


        return result["secure_url"]


    except Exception as e:

        print(
            "❌ Cloudinary Upload Error:"
        )

        print(e)

        return None