import io
import base64
import logging
import numpy as np
from PIL import Image
from flask import Flask, request, jsonify, render_template, send_file
from flask_cors import CORS
from elasticsearch import Elasticsearch
from feature_extractor import FeatureExtractor
import os

# -----------------------------------------------------------------------------
# App setup & Initialization (Remains the same)
# -----------------------------------------------------------------------------
app = Flask(__name__)
CORS(app)
logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(message)s')

extractor = FeatureExtractor()
logging.info("Feature extractor initialized successfully.")

try:
    es = Elasticsearch(
        [{'host': 'localhost', 'port': 9200, 'scheme': 'http'}],
        request_timeout=60
    )
    if not es.ping():
        raise Exception("Cannot connect to Elasticsearch")
    logging.info("Connected to Elasticsearch successfully.")
except Exception as e:
    logging.error(f"Failed to connect to Elasticsearch: {e}")
    es = None

# Directory containing your original images 
IMAGES_DIR = r"D:\images"
INDEX_NAME = 'my-image-embeddings'


# -----------------------------------------------------------------------------
# Routes (Remain the same)
# -----------------------------------------------------------------------------
@app.route('/')
def index():
    return render_template('index.html')


@app.route('/extract_features', methods=['POST'])
def extract_features():
    try:
        data = request.get_json()
        img_data = base64.b64decode(data['image'])
        img = Image.open(io.BytesIO(img_data)).convert('RGB')
        features = extractor.extract(img)

        logging.info("Features extracted successfully.")
        return jsonify({'features': features.tolist()})
    except Exception as e:
        logging.error(f"Error extracting features: {e}")
        return jsonify({'error': str(e)}), 400


@app.route('/search', methods=['POST'])
def search():
    try:
        data = request.get_json()
        query_features = np.array(data.get('features', [])) 
        tag_query = data.get('tagQuery', '').strip() 
        metric = data.get('metric', "cosineSimilarity(params.query_vector, 'image_embedding') + 1.0")
        top_n = int(data.get('topK', 5))

        if not es:
            raise Exception("Elasticsearch not connected")

        logging.info(f"Search started with tags: '{tag_query}', top_n={top_n}")
        
        similar_images = search_similar_images(query_features, metric, top_n, tag_query)
        logging.info(f"Search returned {len(similar_images)} results.")
        return jsonify(similar_images)
    except Exception as e:
        logging.error(f"Search error: {e}")
        return jsonify({'error': str(e)}), 500


def search_similar_images(query_features, metric, top_n=5, tag_query=None):
    # 1. Define the Tag Filter
    tag_filter = {"match_all": {}}
    
    if tag_query:
        # 🌟 CORRECTED LOGIC: Use a 'bool' query to prioritize exact matches 🌟
        tag_filter = {
            "bool": {
                "should": [
                    { 
                        # 1. High Priority: Exact Match (Boosted) 
                        "match": {
                            "tags": {
                                "query": tag_query,
                                "boost": 2 # Doubles the relevance score for exact matches
                            }
                        }
                    },
                    {
                        # 2. Lower Priority: Fuzzy Match (Only if exact match fails or is sparse)
                        "fuzzy": {
                            "tags": {
                                "value": tag_query,
                                "fuzziness": "AUTO" 
                            }
                        }
                    }
                ],
                # 'minimum_should_match' is 1, meaning at least one clause must match.
                "minimum_should_match": 1
            }
        }
        
    # 2. Define the Final Query Body
    if query_features.size > 0:
        # CASE A: Vector Search (Image uploaded)
        final_query_body = {
            "script_score": {
                "query": tag_filter, # The tag filter (now prioritizing exact match) is applied
                "script": {
                    "source": metric,
                    "params": {"query_vector": query_features.tolist()}
                }
            }
        }
    else:
        # CASE B: Text Search only 
        final_query_body = tag_filter
        
    query = {
        "size": top_n,
        "_source": ["image_id", "image_name", "relative_path", "tags"], 
        "query": final_query_body
    }
    
    if es:
        response = es.search(index=INDEX_NAME, body=query)
        return [
            {
                'image_id': hit['_source']['image_id'],
                'image_name': hit['_source']['image_name'],
                'relative_path': hit['_source']['relative_path'],
                'tags': hit['_source'].get('tags', []) 
            }
            for hit in response['hits']['hits']
        ]
    return []


@app.route('/images/<path:filename>')
def serve_image(filename):
    """Serve images directly from the IMAGES_DIR."""
    abs_path = os.path.join(IMAGES_DIR, filename)
    if os.path.exists(abs_path):
        return send_file(abs_path)
    logging.warning(f"Image not found: {abs_path}")
    return "Image not found", 404


if __name__ == '__main__':
    app.run(debug=True)
    