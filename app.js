const form = document.querySelector('#diagnosis-form')
const fields = document.querySelector('#fields')
const button = form.querySelector('button[type="submit"]')
const fileUpload = document.querySelector('#file-upload')
const btnUpload = document.querySelector('#btn-upload')
const fileStatus = document.querySelector('#file-status')
const emptyState = document.querySelector('#empty-state')
const result = document.querySelector('#result')
const errorBox = document.querySelector('#error')
const diagnosis = document.querySelector('#diagnosis')
const confidenceBar = document.querySelector('#confidence-bar')
const confidenceText = document.querySelector('#confidence-text')
const adviceText = document.querySelector('#advice-text')
const modeLabel = document.querySelector('#mode-label')

let detectedFeatures = []

function labelText(name) {
  return name.replace(/^0_/, '').replaceAll('_', ' ')
}

function renderFields(featureNames) {
  detectedFeatures = featureNames
  fields.replaceChildren(...featureNames.map(name => {
    const label = document.createElement('label')
    label.textContent = labelText(name)

    const input = document.createElement('input')
    input.name = name
    input.type = 'number'
    input.step = 'any'
    input.required = true
    input.value = ''

    label.append(input)
    return label
  }))
}

function formPayload() {
  return Object.fromEntries([...new FormData(form)].map(([key, value]) => [key, Number(value)]))
}

function showError(message) {
  errorBox.textContent = message
  errorBox.classList.remove('hidden')
  result.classList.add('hidden')
  emptyState.classList.remove('hidden')
}

function render(data) {
  errorBox.classList.add('hidden')
  emptyState.classList.add('hidden')
  result.classList.remove('hidden')

  diagnosis.textContent = data.diagnosis
  diagnosis.className = data.status_class || (data.diagnosis?.includes('Heart Failure') ? 'danger' : 'success')
  adviceText.textContent = data.advice || 'Tidak ada catatan tambahan.'
  modeLabel.textContent = `Mode: ${data.mode || 'API'}`

  if (typeof data.confidence === 'number') {
    const percent = Math.round(data.confidence * 100)
    confidenceBar.style.width = `${Math.min(percent, 100)}%`
    confidenceText.textContent = `${percent}% yakin`
  } else {
    confidenceBar.style.width = '0%'
    confidenceText.textContent = 'Confidence tidak tersedia.'
  }
}

async function loadFeatures() {
  try {
    const response = await fetch('/api/features')
    const data = await response.json()
    if (!response.ok) throw new Error(data.error || 'Gagal membaca daftar fitur')
    renderFields(data.features)
  } catch (error) {
    showError(error.message)
  }
}

btnUpload.addEventListener('click', () => fileUpload.click())

fileUpload.addEventListener('change', async () => {
  const file = fileUpload.files[0]
  if (!file) return

  fileStatus.textContent = `Membaca ${file.name}...`
  
  const formData = new FormData()
  formData.append('file', file)

  try {
    const response = await fetch('/api/parse-file', {
      method: 'POST',
      body: formData
    })
    const data = await response.json()
    if (!response.ok) throw new Error(data.error || 'Gagal memproses file')

    // Isi form input otomatis dari data file yang berhasil dibaca
    const inputs = form.querySelectorAll('input[type="number"]')
    let filledCount = 0
    inputs.forEach(input => {
      if (data.data && data.data[input.name] !== undefined) {
        input.value = data.data[input.name]
        filledCount++
      }
    })

    fileStatus.textContent = `✓ Berhasil memuat ${filledCount} parameter dari ${file.name}`
    document.querySelector('.advanced-box').open = true
  } catch (error) {
    fileStatus.textContent = `⚠ ${error.message}`
    showError(error.message)
  }
})

form.addEventListener('submit', async event => {
  event.preventDefault()
  button.disabled = true
  button.textContent = 'Memproses...'

  try {
    const response = await fetch('/api/predict', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(formPayload()),
    })
    const data = await response.json()
    if (!response.ok) throw new Error(data.error || 'Prediksi gagal')
    render(data)
  } catch (error) {
    showError(error.message)
  } finally {
    button.disabled = false
    button.textContent = 'Prediksi'
  }
})

loadFeatures()
