const dropzone = document.getElementById('dropzone');
const fileInput = document.getElementById('fileInput');
const errorMsg = document.getElementById('errorMsg');

const panelUpload = document.getElementById('panel-upload');
const panelLoading = document.getElementById('panel-loading');
const panelResult = document.getElementById('panel-result');

const loadingFile = document.getElementById('loadingFile');
const loadingText = document.getElementById('loadingText');

const resultFilename = document.getElementById('resultFilename');
const resultText = document.getElementById('resultText');

const copyBtn = document.getElementById('copyBtn');
const downloadBtn = document.getElementById('downloadBtn');
const newFileBtn = document.getElementById('newFileBtn');

const tabFileBtn = document.getElementById('tabFileBtn');
const tabTextBtn = document.getElementById('tabTextBtn');
const tabFile = document.getElementById('tabFile');
const tabText = document.getElementById('tabText');

const textInput = document.getElementById('textInput');
const charCount = document.getElementById('charCount');
const simplifyTextBtn = document.getElementById('simplifyTextBtn');

let lastSimplifiedText = '';
let lastFilename = '';

// --- Tab switching ---

tabFileBtn.addEventListener('click', () => {
  tabFileBtn.classList.add('active');
  tabTextBtn.classList.remove('active');
  tabFile.classList.remove('hidden');
  tabText.classList.add('hidden');
  errorMsg.textContent = '';
});

tabTextBtn.addEventListener('click', () => {
  tabTextBtn.classList.add('active');
  tabFileBtn.classList.remove('active');
  tabText.classList.remove('hidden');
  tabFile.classList.add('hidden');
  errorMsg.textContent = '';
});

textInput.addEventListener('input', () => {
  charCount.textContent = `${textInput.value.length} characters`;
});

// --- Dropzone interactions ---

dropzone.addEventListener('click', () => fileInput.click());

dropzone.addEventListener('dragover', (e) => {
  e.preventDefault();
  dropzone.classList.add('dragover');
});

dropzone.addEventListener('dragleave', () => {
  dropzone.classList.remove('dragover');
});

dropzone.addEventListener('drop', (e) => {
  e.preventDefault();
  dropzone.classList.remove('dragover');
  if (e.dataTransfer.files.length) {
    handleFile(e.dataTransfer.files[0]);
  }
});

fileInput.addEventListener('change', () => {
  if (fileInput.files.length) {
    handleFile(fileInput.files[0]);
  }
});

simplifyTextBtn.addEventListener('click', () => {
  const text = textInput.value.trim();
  if (!text) {
    errorMsg.textContent = 'Please paste some text first.';
    return;
  }
  handlePastedText(text);
});

// --- Loading text rotation ---

const loadingMessagesFile = [
  'Reading your document…',
  'Pulling out the text…',
  'Rewriting it in plain words…',
  'Almost there…'
];
const loadingMessagesText = [
  'Reading your text…',
  'Rewriting it in plain words…',
  'Almost there…'
];
let loadingInterval = null;

function startLoadingMessages(messages) {
  let i = 0;
  loadingText.textContent = messages[0];
  loadingInterval = setInterval(() => {
    i = (i + 1) % messages.length;
    loadingText.textContent = messages[i];
  }, 2200);
}

function stopLoadingMessages() {
  clearInterval(loadingInterval);
}

// --- Shared UI helpers ---

function showPanel(panel) {
  [panelUpload, panelLoading, panelResult].forEach(p => p.classList.add('hidden'));
  panel.classList.remove('hidden');
}

function showResult(filename, simplifiedText) {
  lastSimplifiedText = simplifiedText;
  lastFilename = filename;
  resultFilename.textContent = filename;
  resultText.textContent = simplifiedText;
  showPanel(panelResult);
}

// --- File upload flow ---

async function handleFile(file) {
  errorMsg.textContent = '';

  const allowedExt = ['pdf', 'docx', 'pptx', 'txt'];
  const ext = file.name.split('.').pop().toLowerCase();
  if (!allowedExt.includes(ext)) {
    errorMsg.textContent = `Unsupported file type ".${ext}". Please use PDF, DOCX, PPTX, or TXT.`;
    return;
  }
  if (file.size > 20 * 1024 * 1024) {
    errorMsg.textContent = 'That file is over the 20MB limit.';
    return;
  }

  loadingFile.textContent = file.name;
  showPanel(panelLoading);
  startLoadingMessages(loadingMessagesFile);

  const formData = new FormData();
  formData.append('file', file);

  try {
    const res = await fetch('/api/simplify', {
      method: 'POST',
      body: formData
    });
    const data = await res.json();

    stopLoadingMessages();

    if (!res.ok) {
      showPanel(panelUpload);
      errorMsg.textContent = data.error || 'Something went wrong. Please try again.';
      return;
    }

    showResult(data.filename, data.simplified_text);

  } catch (err) {
    stopLoadingMessages();
    showPanel(panelUpload);
    errorMsg.textContent = 'Could not reach the server. Is it running?';
  } finally {
    fileInput.value = '';
  }
}

// --- Pasted text flow ---

async function handlePastedText(text) {
  errorMsg.textContent = '';

  loadingFile.textContent = 'Pasted text';
  showPanel(panelLoading);
  startLoadingMessages(loadingMessagesText);

  try {
    const res = await fetch('/api/simplify-text', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text })
    });
    const data = await res.json();

    stopLoadingMessages();

    if (!res.ok) {
      showPanel(panelUpload);
      errorMsg.textContent = data.error || 'Something went wrong. Please try again.';
      return;
    }

    showResult('Pasted text', data.simplified_text);
    textInput.value = '';
    charCount.textContent = '0 characters';

  } catch (err) {
    stopLoadingMessages();
    showPanel(panelUpload);
    errorMsg.textContent = 'Could not reach the server. Is it running?';
  }
}

// --- Result actions ---

copyBtn.addEventListener('click', async () => {
  try {
    await navigator.clipboard.writeText(lastSimplifiedText);
    const original = copyBtn.textContent;
    copyBtn.textContent = 'Copied!';
    setTimeout(() => (copyBtn.textContent = original), 1500);
  } catch (e) {
    errorMsg.textContent = 'Could not copy to clipboard.';
  }
});

downloadBtn.addEventListener('click', () => {
  const blob = new Blob([lastSimplifiedText], { type: 'text/plain' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  const baseName = lastFilename.replace(/\.[^/.]+$/, '');
  a.href = url;
  a.download = `${baseName}_simplified.txt`;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
});

newFileBtn.addEventListener('click', () => {
  errorMsg.textContent = '';
  showPanel(panelUpload);
});
