<script setup>
import { computed } from 'vue'

const props = defineProps({ documents: { type: Array, default: () => [] }, selectedId: String })
const selectedDocument = computed(() => props.documents.find((document) => document.id === props.selectedId))
const emit = defineEmits(['select', 'remove'])
</script>

<template>
  <section class="panel documents-panel">
    <div class="section-heading">
      <div>
        <p class="eyebrow">THƯ VIỆN CỦA BẠN</p>
        <h2>Tài liệu đã nạp <span class="count-pill">{{ documents.length }}</span></h2>
      </div>
    </div>
    <div v-if="!documents.length" class="empty-state">
      Tài liệu bạn tải lên sẽ xuất hiện tại đây.
    </div>
    <ul v-else class="document-list">
      <li v-for="document in documents" :key="document.id">
        <button class="document-select" :class="{ active: selectedId === document.id }" @click="emit('select', document.id)">
          <span class="pdf-icon">PDF</span>
          <span class="document-info">
            <strong>{{ document.filename }}</strong>
            <small>{{ document.page_count }} trang · {{ document.section_count }} mục · {{ document.chunk_count }} đoạn</small>
          </span>
          <span v-if="selectedId === document.id" class="selected-mark">✓</span>
        </button>
        <button class="remove-button" :aria-label="`Xóa ${document.filename}`" title="Xóa tài liệu" @click="emit('remove', document.id)">×</button>
      </li>
    </ul>
    <div v-if="selectedDocument?.sections?.length" class="section-summary">
      <p class="section-summary-title">Mục được nhận diện</p>
      <div
        v-for="section in selectedDocument.sections"
        :key="section.id"
        class="section-summary-row"
      >
        <span>{{ section.title }}</span>
        <small>tr. {{ section.start_page }}–{{ section.end_page }}</small>
      </div>
    </div>
  </section>
</template>
