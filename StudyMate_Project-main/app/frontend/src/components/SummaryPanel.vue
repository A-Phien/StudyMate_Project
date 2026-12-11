<script setup>
import { ref, watch } from 'vue'

const props = defineProps({
  documentId: { type: String, default: '' },
  sections: { type: Array, default: () => [] },
  summary: { type: Object, default: null },
  busy: Boolean,
})
const emit = defineEmits(['summarize'])
const sectionId = ref('')
const length = ref('short')

watch(() => props.documentId, () => {
  sectionId.value = ''
})

watch(() => props.sections, (sections) => {
  if (!sections.some((section) => section.id === sectionId.value)) sectionId.value = ''
})

function submit() {
  emit('summarize', { sectionId: sectionId.value, length: length.value })
}
</script>

<template>
  <section class="panel summary-panel">
    <div class="section-heading">
      <div>
        <p class="eyebrow">NẮM Ý CHÍNH NHANH</p>
        <h2>Tóm tắt tài liệu</h2>
      </div>
      <span class="step-number">02</span>
    </div>

    <div class="summary-controls">
      <label class="summary-control">
        <span>Phạm vi</span>
        <select v-model="sectionId" :disabled="!documentId || busy">
          <option value="">Toàn bộ tài liệu</option>
          <option v-for="section in sections" :key="section.id" :value="section.id">
            {{ section.title }} · tr. {{ section.start_page }}–{{ section.end_page }}
          </option>
        </select>
      </label>
      <label class="summary-control">
        <span>Độ dài</span>
        <select v-model="length" :disabled="!documentId || busy">
          <option value="short">Ngắn · 4 ý</option>
          <option value="detailed">Chi tiết · tối đa 8 ý</option>
        </select>
      </label>
    </div>

    <button class="button button-primary" :disabled="!documentId || busy" @click="submit">
      {{ busy ? 'Đang tạo tóm tắt…' : 'Tóm tắt phần đã chọn' }}
    </button>

    <div v-if="summary" class="summary-output" aria-live="polite">
      <div class="summary-output-heading">
        <div>
          <p class="eyebrow">{{ summary.filename }}</p>
          <h3>{{ summary.scope_title }}</h3>
        </div>
        <span class="summary-method">TextRank</span>
      </div>
      <ol class="summary-points">
        <li v-for="(item, index) in summary.items" :key="`${item.page}-${index}`">
          <p>{{ item.text }}</p>
          <span class="page-badge">Trang {{ item.page }}</span>
        </li>
      </ol>
      <p class="footnote">Đây là tóm tắt trích xuất: app chọn các câu quan trọng có sẵn trong PDF, không viết lại bằng mô hình sinh văn bản.</p>
    </div>

    <p v-else class="footnote">Mỗi ý sẽ dẫn số trang để bạn mở tài liệu và kiểm tra lại nội dung.</p>
  </section>
</template>
