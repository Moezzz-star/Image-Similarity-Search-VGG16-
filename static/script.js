const dropZone = document.getElementById("drop_zone");
const output = document.getElementById("output");
const topKInput = document.getElementById("TopkButt");
const tagQueryInput = document.getElementById("tagQueryInput");
const searchByImageBtn = document.getElementById("search_by_image_btn");
const searchByTagsBtn = document.getElementById("search_by_tags_btn");
const uploadInput = document.createElement("input");
uploadInput.type = "file";
uploadInput.accept = "image/*";

let selectedMetric = "cosineSimilarity(params.query_vector, 'image_embedding') + 1.0";
let topK = 5;
let uploadedImage = null;
let tagQuery = "";

// --- METRIC SELECTION ---
document.querySelectorAll(".metric-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
        document.querySelectorAll(".metric-btn").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        selectedMetric = btn.dataset.metric;
        console.log("Selected metric:", selectedMetric);

        // Re-run search if a mode is active (image or text)
        if (uploadedImage || tagQuery) extractAndSearch(uploadedImage);
    });
});

// --- INPUT LISTENERS ---
topKInput.addEventListener("change", () => {
    const val = parseInt(topKInput.value);
    if (!isNaN(val) && val > 0) topK = val;
    console.log("Top K:", topK);
    if (uploadedImage || tagQuery) extractAndSearch(uploadedImage);
});

tagQueryInput.addEventListener("input", () => {
    tagQuery = tagQueryInput.value.trim();
    console.log("Tag Query:", tagQuery);
});

// --- SEARCH BUTTON LISTENERS ---
searchByImageBtn.addEventListener("click", () => {
    if (uploadedImage) {
        extractAndSearch(uploadedImage);
    } else {
        output.innerHTML = "<p style='color:orange;'>⚠️ Please upload an image first for Vector Search.</p>";
    }
});

searchByTagsBtn.addEventListener("click", () => {
    tagQuery = tagQueryInput.value.trim();
    if (tagQuery) {
        extractAndSearch(null);
    } else {
        output.innerHTML = "<p style='color:orange;'>⚠️ Please enter text in the tag filter input for Text Search.</p>";
    }
});

// --- DRAG & DROP EVENTS ---
dropZone.addEventListener("dragover", (e) => {
    e.preventDefault();
    dropZone.classList.add("highlight");
});

dropZone.addEventListener("dragleave", () => dropZone.classList.remove("highlight"));

dropZone.addEventListener("drop", (e) => {
    e.preventDefault();
    dropZone.classList.remove("highlight");
    const file = e.dataTransfer.files[0];
    if (file) handleImage(file);
});

document.getElementById("upload_btn").addEventListener("click", () => uploadInput.click());

uploadInput.addEventListener("change", () => {
    if (uploadInput.files.length > 0) handleImage(uploadInput.files[0]);
});

// --- HANDLE IMAGE ---
function handleImage(file) {
    if (!file.type.startsWith("image/")) return alert("Please upload an image file.");
    const reader = new FileReader();

    reader.onload = function (event) {
        uploadedImage = event.target.result;

        dropZone.innerHTML = `
            <img src="${uploadedImage}" alt="Uploaded Image">
            <button id="change_image_btn">Change Image</button>
        `;
        document.getElementById("change_image_btn").addEventListener("click", () => uploadInput.click());

        extractAndSearch(uploadedImage);
    };

    reader.readAsDataURL(file);
}

// --- EXTRACT + SEARCH PIPELINE ---
function extractAndSearch(base64Image) {
    tagQuery = tagQueryInput.value.trim();
    const imagePart = base64Image ? base64Image.split(",")[1] : null;

    if (imagePart) {
        // Vector Search
        output.innerHTML = `<p>Mode: <b>Vector Search</b>. Searching... (Tags filter: ${tagQuery || 'None'})</p>`;

        fetch("/extract_features", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ image: imagePart }),
        })
        .then((res) => res.json())
        .then((data) => {
            if (data.error) throw new Error(data.error);
            runSearch(data.features);
        })
        .catch((err) => {
            console.error("Feature Extraction Error:", err);
            output.innerHTML = `<p style="color:red;">Feature Extraction Error: ${err}</p>`;
        });

    } else if (tagQuery) {
        // Text Search
        output.innerHTML = `<p>Mode: <b>Text Search</b>. Searching for tags: "${tagQuery}"</p>`;
        runSearch([]);
    } else {
        output.innerHTML = "<p>Please <b>upload an image</b> or <b>enter tags</b> and select a search button.</p>";
    }
}

// --- RUN SEARCH ---
function runSearch(features) {
    fetch("/search", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
            features: features,
            metric: selectedMetric,
            topK: topK,
            tagQuery: tagQuery,
        }),
    })
    .then((res) => res.json())
    .then((similarImages) => {
        if (!Array.isArray(similarImages)) throw new Error("Unexpected response");
        renderResults(similarImages);
    })
    .catch((err) => {
        console.error("Search Error:", err);
        output.innerHTML = `<p style="color:red;">Search Error: ${err.message}</p>`;
    });
}

// --- RENDER RESULTS ---
function renderResults(similarImages) {
    const gridContainer = document.createElement("div");
    gridContainer.classList.add("grid-container");

    similarImages.forEach((img) => {
        const itemWrapper = document.createElement("div");
        itemWrapper.classList.add("grid-item-wrapper");

        const imgElement = document.createElement("img");
        imgElement.src = `/images/${img.relative_path}`;
        imgElement.alt = img.image_name;
        imgElement.classList.add("grid-item");

        itemWrapper.appendChild(imgElement);
        gridContainer.appendChild(itemWrapper);
    });

    output.innerHTML = `<h3>Similar Images (${similarImages.length} results):</h3>`;
    output.appendChild(gridContainer);
}
