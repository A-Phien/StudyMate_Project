<script setup>
import { computed, onMounted, ref } from 'vue'
import DocumentList from './components/DocumentList.vue'
import PdfUploader from './components/PdfUploader.vue'
import SearchPanel from './components/SearchPanel.vue'
import StudyPanel from './components/StudyPanel.vue'
import SummaryPanel from './components/SummaryPanel.vue'
import SourceResult from './components/SourceResult.vue'
import { answerDocument, getDocuments, removeDocument, summarizeDocument, uploadDocuments } from './services/api'

const documents = ref([])
const selectedId = ref('')
const selectedSectionId = ref('')
const results = ref([])
const lastQuestion = ref('')
const answerText = ref('')
const summary = ref(null)
const status = ref('')
const error = ref('')
const busy = ref(false)
const uploader = ref(null)
const selectedDocument = computed(() => documents.value.find((item) => item.id === selectedId.value))

async function refreshDocuments() {
  documents.value = await getDocuments()
  if (!documents.value.some((document) => document.id === selectedId.value)) {
    selectedId.value = documents.value[0]?.id || ''
    selectedSectionId.value = ''
  }
  const currentSections = selectedDocument.value?.sections || []
  if (!currentSections.some((section) => section.id === selectedSectionId.value)) {
    selectedSectionId.value = ''
  }
}

async function upload(files) {
  busy.value = true
  error.value = ''
  status.value = ''
  try {
    const response = await uploadDocuments(files)
    await refreshDocuments()
    const lastUploaded = response.documents.at(-1)
    if (lastUploaded) selectedId.value = lastUploaded.id
    selectedSectionId.value = ''
    results.value = []
    lastQuestion.value = ''
    answerText.value = ''
    summary.value = null
    if (response.documents.length) {
      status.value = `Đã nạp thành công ${response.documents.length} tài liệu.`
    }
    if (response.errors.length) {
      error.value = response.errors.map((item) => `${item.filename}: ${item.message}`).join(' · ')
    }
    if (!response.documents.length && !response.errors.length) {
      error.value = 'Không nhận được file nào để xử lý.'
    }
    uploader.value?.clearSelection()
  } catch (exception) {
    error.value = exception.message
  } finally {
    busy.value = false
  }
}

async function summarize({ sectionId, length }) {
  if (!selectedId.value) return
  busy.value = true
  error.value = ''
  status.value = ''
  summary.value = null
  try {
    summary.value = await summarizeDocument(selectedId.value, sectionId, length)
    status.value = `Đã tóm tắt ${summary.value.scope_title}. Mỗi ý có trang nguồn để đối chiếu.`
  } catch (exception) {
    error.value = exception.message
  } finally {
    busy.value = false
  }
}

async function search(query) {
  if (!selectedId.value) return
  busy.value = true
  error.value = ''
  status.value = ''
  results.value = []
  lastQuestion.value = ''
  answerText.value = ''
  try {
    const response = await answerDocument(selectedId.value, query, selectedSectionId.value)
    lastQuestion.value = response.query
    answerText.value = response.answer
    results.value = response.sources
    status.value = response.sources.length
      ? `Câu trả lời có ${response.sources.length} nguồn để đối chiếu.`
      : response.used_gemini
        ? 'Gemini chưa thể xác định căn cứ đủ chắc chắn trong các đoạn tìm được.'
        : 'Không tìm thấy nguồn đủ liên quan; Gemini chưa được gọi.'
  } catch (exception) {
    error.value = exception.message
  } finally {
    busy.value = false
  }
}

function selectDocument(documentId) {
  selectedId.value = documentId
  selectedSectionId.value = ''
  results.value = []
  summary.value = null
  lastQuestion.value = ''
  answerText.value = ''
  status.value = ''
  error.value = ''
}

function selectSection(sectionId) {
  selectedSectionId.value = sectionId
  results.value = []
  lastQuestion.value = ''
  answerText.value = ''
  status.value = ''
}

async function deleteDocument(documentId) {
  if (!window.confirm('Xóa vĩnh viễn PDF và toàn bộ lịch sử học tập của tài liệu này?')) return
  error.value = ''
  try {
    await removeDocument(documentId)
    await refreshDocuments()
    results.value = []
    lastQuestion.value = ''
    answerText.value = ''
    summary.value = null
    status.value = 'Đã xóa tài liệu và tiến độ liên quan khỏi dữ liệu local.'
  } catch (exception) {
    error.value = exception.message
  }
}

onMounted(async () => {
  try {
    await refreshDocuments()
  } catch {
    error.value = 'Chưa kết nối được backend. Hãy kiểm tra API Python đang chạy tại cổng 8000.'
  }
})
</script>

<template>
  <div class="app-shell">
    <header class="topbar">
      <a class="wordmark" href="#top" aria-label="StudyMate trang chủ"><span class="brand-mark">S</span> StudyMate</a>
      <span class="topbar-note">Trợ lý học tập từ tài liệu của bạn</span>
      <span class="local-badge"><span></span> Bản chạy local</span>
    </header>

    <main id="top" class="page-wrap">
      <section class="hero">
        <div class="hero-copy">
          <p class="eyebrow">HỌC TẬP CÓ TRỌNG TÂM</p>
          <h1>Biến tài liệu dài<br /><em>thành kiến thức dễ tìm.</em></h1>
          <p class="hero-description">Tải bài giảng lên, tra cứu nội dung cần học và luôn thấy trang nguồn để kiểm chứng.</p>
        </div>
        <div class="hero-art" aria-hidden="true">
          <div class="orbit orbit-one"></div><div class="orbit orbit-two"></div>
          <div class="book-stack"><span></span><span></span><span></span><b>PDF</b></div>
          <div class="spark spark-one">✳</div><div class="spark spark-two">✦</div>
        </div>
      </section>

      <div v-if="status" class="status-banner success"><span>✓</span>{{ status }}</div>
      <div v-if="error" class="status-banner error"><span>!</span>{{ error }}</div>

      <div class="workspace-grid">
        <div class="main-column">
          <PdfUploader ref="uploader" :busy="busy" @upload="upload" />
          <SummaryPanel
            :document-id="selectedId"
            :sections="selectedDocument?.sections || []"
            :summary="summary"
            :busy="busy"
            @summarize="summarize"
          />
          <SearchPanel
            :busy="busy"
            :enabled="Boolean(selectedId)"
            :sections="selectedDocument?.sections || []"
            :section-id="selectedSectionId"
            @select-section="selectSection"
            @search="search"
          />
          <StudyPanel
            v-if="selectedDocument"
            :key="selectedDocument.id"
            :document-id="selectedDocument.id"
            :filename="selectedDocument.filename"
            :sections="selectedDocument.sections || []"
          />
        </div>
        <DocumentList :documents="documents" :selected-id="selectedId" @select="selectDocument" @remove="deleteDocument" />
      </div>

      <SourceResult :question="lastQuestion" :answer="answerText" :results="results" />

      <footer class="page-footer">
        <span>StudyMate · Bản thử nghiệm</span>
        <span>Tra cứu từ nội dung PDF có thể trích xuất</span>
      </footer>
    </main>
  </div>
</template>
