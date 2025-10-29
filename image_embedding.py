from feature_extractor import FeatureExtractor
from elasticsearch import Elasticsearch
from PIL import Image
import os
import time

# --- Tag and Resume Configuration (ADJUST AS NEEDED) ---
TAGS_ROOT_PATH = r'D:\IndexationZiedNour\tags_raw\tags_raw'
START_IMAGE_ID_NUM = 190000 # <-- SCRIPT WILL START PROCESSING HERE
# --------------------------------------------------------

def get_tags_from_disk(image_id_str):
    """
    Looks up tags from the disk using the corrected folder structure (0-99).
    """
    try:
        image_number = int(image_id_str) 
        folder_index_number = image_number // 10000
        folder_name = str(folder_index_number) 
        
        # Build the full file path: D:\...\tags_raw\0\1.txt
        folder_path = os.path.join(TAGS_ROOT_PATH, folder_name)
        tag_file_path = os.path.join(folder_path, f'{image_id_str}.txt')
        
        if os.path.exists(tag_file_path):
            with open(tag_file_path, 'r', encoding='utf-8') as f:
                content = f.read().strip()
                # Split and clean tags
                tags = [tag.strip().lower() for tag in content.split() if tag.strip()]
            return tags
        
    except (ValueError, Exception):
        pass
        
    return []

# ----------------------------------------------------------------------

def create_image_embeddings(es_host):
    es = Elasticsearch(
        es_host,
        request_timeout=ES_TIMEOUT,
    )
    
    index_name = 'my-image-embeddings'
    
    # Ensure index exists (Mapping check should be done separately)
    if not es.indices.exists(index=index_name):
        print(f"Creating index '{index_name}'...")
        # NOTE: Add your full index mapping here if creating from scratch
        es.indices.create(index=index_name) 
    
    feature_extractor = FeatureExtractor()

    images_directory = r'D:\images' 
    processed_count = 0
    start_time = time.time()

    for root, dirs, files in os.walk(images_directory):
        for file in files:
            if file.lower().endswith(('jpeg', 'jpg', 'png')):
                image_path = os.path.join(root, file)
                image_id = os.path.splitext(file)[0]
                
                # --- 🎯 CRITICAL RESUME FILTERING LOGIC ---
                try:
                    # Skip image IDs less than the starting number
                    if int(image_id) < START_IMAGE_ID_NUM:
                        continue
                except ValueError:
                    # Decide if you want to skip non-numeric IDs or process them.
                    # Here, we skip them if they appear before the resume point.
                    continue 
                # --- END CRITICAL FILTERING LOGIC ---

                try:
                    img = Image.open(image_path)
                    embedding = feature_extractor.extract(img)
                    
                    # Integrate Tags
                    image_tags = get_tags_from_disk(image_id)
                    
                    doc = {
                        "image_id": image_id,
                        "image_name": file,
                        "image_embedding": embedding.tolist(),
                        "relative_path": os.path.relpath(image_path, images_directory),
                        "tags": image_tags 
                    }
                    
                    es.index(index=index_name, document=doc)
                    processed_count += 1
                    
                    # Log progress
                    elapsed_time = time.time() - start_time
                    rate = processed_count / elapsed_time if elapsed_time > 0 else 0
                    print(f"✅ Indexed {file} (Rate: {rate:.2f} docs/sec)")
                    
                except Exception as e:
                    print(f"❌ Error processing {file}: {e}")
    
    print(f"\n--- RESUME COMPLETE ---")
    print(f"Total documents processed from ID {START_IMAGE_ID_NUM}: {processed_count}")
    print(f"Total time: {time.time() - start_time:.2f} seconds")

if __name__ == '__main__':
    ES_HOST = "http://127.0.0.1:9200/"
    # Constants from your original script
    ES_USER = "elastic"
    ES_PASSWORD = "elastic"
    ES_TIMEOUT = 360000
    DEST_INDEX = "my-image-embeddings"
    DELETE_EXISTING = True
    CHUNK_SIZE = 100

    try:
        create_image_embeddings(ES_HOST)
    except Exception as e:
        print(f"An error occurred while creating image embeddings: {e}")