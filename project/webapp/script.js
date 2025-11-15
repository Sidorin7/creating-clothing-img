const API_BASE = window.APP_CONFIG?.API_BASE || window.location.origin.replace(/\/$/, "");
const dropZone = document.getElementById("drop-zone");
const fileInput = document.getElementById("file-input");
const refreshBtn = document.getElementById("refresh-btn");
const generateBtn = document.getElementById("generate-btn");
const clothesList = document.getElementById("clothes-list");
const outfitsGrid = document.getElementById("outfits-grid");
const userIdInput = document.getElementById("userIdInput");

const tg = window.Telegram?.WebApp;
const state = {
  userId: "",
  initData: "",
  clothes: [],
  outfits: [],
};

function initTelegram() {
  if (tg) {
    tg.ready();
    state.initData = tg.initData || "";
    const tgUser = tg.initDataUnsafe?.user;
    if (tgUser?.id) {
      state.userId = tgUser.id.toString();
    }
    tg.expand();
  } else {
    userIdInput.addEventListener("input", (event) => {
      state.userId = event.target.value.trim();
    });
  }
}

function requireUserId() {
  if (!state.userId) {
    alert("User ID is required. Open via Telegram or set it manually.");
    throw new Error("Missing user id");
  }
}

function renderClothes() {
  clothesList.innerHTML = "";
  if (!state.clothes.length) {
    clothesList.innerHTML = "<li>No items yet.</li>";
    return;
  }
  state.clothes.forEach((item) => {
    const li = document.createElement("li");
    li.innerHTML = `
      <label>
        <input type="checkbox" name="clothing-select" value="${item.id}" />
        <img src="${API_BASE}${item.image_url}" alt="${item.type}" />
        <div>
          <strong>${item.type}</strong>
          <span>${item.colors.join(", ")} • ${item.style}</span>
        </div>
      </label>
    `;
    clothesList.appendChild(li);
  });
}

function renderOutfits() {
  outfitsGrid.innerHTML = "";
  if (!state.outfits.length) {
    outfitsGrid.innerHTML = "<p>No outfits generated yet.</p>";
    return;
  }
  state.outfits.forEach((outfit) => {
    const card = document.createElement("article");
    card.className = "outfit-card";
    card.innerHTML = `
      <img src="${API_BASE}${outfit.image_url}" alt="Outfit" />
      <div class="meta">
        <time>${new Date(outfit.created_at).toLocaleString()}</time>
        <p>${outfit.prompt}</p>
      </div>
    `;
    outfitsGrid.appendChild(card);
  });
}

async function fetchJSON(url, options) {
  const response = await fetch(url, options);
  if (!response.ok) {
    const message = await response.text();
    throw new Error(message || "Request failed");
  }
  return response.json();
}

async function loadClothes() {
  requireUserId();
  state.clothes = await fetchJSON(`${API_BASE}/api/clothes?user_id=${state.userId}`);
  renderClothes();
}

async function loadOutfits() {
  requireUserId();
  state.outfits = await fetchJSON(`${API_BASE}/api/outfits?user_id=${state.userId}`);
  renderOutfits();
}

async function uploadFiles(files) {
  requireUserId();
  const uploads = Array.from(files).map(async (file) => {
    const formData = new FormData();
    formData.append("user_id", state.userId);
    formData.append("file", file);
    if (state.initData) {
      formData.append("init_data", state.initData);
    }
    const response = await fetch(`${API_BASE}/api/upload`, {
      method: "POST",
      body: formData,
    });
    if (!response.ok) {
      throw new Error(await response.text());
    }
    return response.json();
  });
  await Promise.all(uploads);
  await loadClothes();
}

async function generateOutfits() {
  requireUserId();
  const selected = Array.from(
    document.querySelectorAll('input[name="clothing-select"]:checked')
  ).map((input) => Number(input.value));
  if (!selected.length) {
    alert("Select at least one clothing item.");
    return;
  }
  const payload = {
    user_id: state.userId,
    clothing_ids: selected,
  };
  if (state.initData) {
    payload.init_data = state.initData;
  }
  const response = await fetch(`${API_BASE}/api/generate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    alert(await response.text());
    return;
  }
  const outfit = await response.json();
  state.outfits.unshift(outfit);
  renderOutfits();
}

dropZone.addEventListener("click", () => fileInput.click());
dropZone.addEventListener("dragover", (event) => {
  event.preventDefault();
  dropZone.classList.add("drag-over");
});
dropZone.addEventListener("dragleave", () => dropZone.classList.remove("drag-over"));
dropZone.addEventListener("drop", (event) => {
  event.preventDefault();
  dropZone.classList.remove("drag-over");
  if (event.dataTransfer?.files?.length) {
    uploadFiles(event.dataTransfer.files).catch((error) =>
      alert(error.message)
    );
  }
});
fileInput.addEventListener("change", (event) => {
  if (event.target.files?.length) {
    uploadFiles(event.target.files).catch((error) => alert(error.message));
    fileInput.value = "";
  }
});

refreshBtn.addEventListener("click", () => {
  Promise.all([loadClothes(), loadOutfits()]).catch((error) => alert(error.message));
});

generateBtn.addEventListener("click", () => {
  generateOutfits().catch((error) => alert(error.message));
});

async function bootstrap() {
  initTelegram();
  try {
    await Promise.all([loadClothes(), loadOutfits()]);
  } catch (error) {
    console.warn(error);
  }
}

bootstrap();