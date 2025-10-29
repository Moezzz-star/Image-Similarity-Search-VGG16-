import os
from elasticsearch import Elasticsearch
import time

# --- 1. Configuration (CRITICAL: VERIFY THESE VALUES) ---
ES_HOST = "http://127.0.0.1:9200/"
INDEX_NAME = 'my-image-embeddings'
TAGS_ROOT_PATH = r'D:\IndexationZiedNour\tags_raw\tags_raw' 

# TARGET LIMIT: Process image IDs from 0 up to this number (inclusive)
TARGET_MAX_ID = 188880 
START_ID = 0

# Initialize Elasticsearch Client
es = Elasticsearch(ES_HOST, request_timeout=60)

# ----------------------------------------------------------------------

def get_tags_from_disk(image_id_str):
    """
    Validated logic for looking up tags from the disk (folders 0-99).
    """
    try:
        image_number = int(image_id_str) 
        folder_index_number = image_number // 10000
        folder_name = str(folder_index_number) 
        
        # Build the full file path
        folder_path = os.path.join(TAGS_ROOT_PATH, folder_name)
        tag_file_path = os.path.join(folder_path, f'{image_id_str}.txt')
        
        if os.path.exists(tag_file_path):
            with open(tag_file_path, 'r', encoding='utf-8') as f:
                content = f.read().strip()
                tags = [tag.strip().lower() for tag in content.split() if tag.strip()]
            return tags
        
    except ValueError:
        pass
    except Exception:
        pass
        
    return []

# ----------------------------------------------------------------------

def update_single_document(index_name, image_id_str):
    """
    Updates a single document in Elasticsearch.
    """
    
    # --- Step 1: Look up Tags from Disk ---
    tags = get_tags_from_disk(image_id_str)
    
    if not tags:
        return False

    # --- Step 2: Find Document ID and Perform Update ---
    try:
        # FIX: Passing 'size' inside the body to avoid the DeprecationWarning
        search_result = es.search(index=index_name, body={
            "size": 1, 
            "query": {
                "term": {"image_id": image_id_str}
            }
        })
        
        if not search_result['hits']['hits']:
            return False

        doc_id = search_result['hits']['hits'][0]['_id']
        
        # --- Step 3: Perform Update ---
        response = es.update(
            index=index_name,
            id=doc_id,
            doc={"tags": tags} # Only updates the 'tags' field
        )
        
        if response['result'] in ['updated', 'noop']:
            return True
        else:
            print(f"ERROR: Update failed for ID {image_id_str}. Result: {response['result']}")
            return False

    except Exception as e:
        print(f"CRITICAL ES ERROR for ID {image_id_str}: {e}")
        return False

# ----------------------------------------------------------------------

if __name__ == '__main__':
    
    successful_updates = 0
    total_attempts = 0
    start_time = time.time()

    print(f"--- Starting Sequential Update from ID {START_ID} to {TARGET_MAX_ID} ---")
    
    # Iterate through every possible ID number in the range
    for image_num in range(START_ID, TARGET_MAX_ID + 1):
        image_id_str = str(image_num)
        total_attempts += 1

        if update_single_document(INDEX_NAME, image_id_str):
            successful_updates += 1
        
        # Print progress every 1000 IDs
        if total_attempts % 1000 == 0:
            elapsed = time.time() - start_time
            rate = successful_updates / elapsed
            print(f"PROGRESS: Processed {total_attempts}. Successes: {successful_updates}. Rate: {rate:.2f} docs/sec.")

    final_elapsed = time.time() - start_time
    print(f"\n--- Final Summary ---")
    print(f"Total IDs Processed: {total_attempts}")
    print(f"Successful Updates: {successful_updates}")
    print(f"Time Taken: {final_elapsed:.2f} seconds")
    print(f"Final Average Rate: {successful_updates / final_elapsed:.2f} docs/sec.")