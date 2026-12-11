<script setup>
import { ref } from 'vue'

defineProps({
  busy: Boolean,
  enabled: Boolean,
  sections: { type: Array, default: () => [] },
  sectionId: { type: String, default: '' },
})
const emit = defineEmits(['search', 'select-section'])
const query = ref('')

function submit() {
  const cleanQuery = query.value.trim()
  if (cleanQuery.length >= 2) emit('search', cleanQuery)
}
</script>

<template>
  <section class="panel search-panel">
    <div class="section-heading">
      <div>
        <p class="eyebrow">TRA CỨU CÓ NGUỒN</p>
        <h2>Hỏi trong tài liệu</h2>
      </div>
      <span class="step-number">03</span>
    </div>
    <label class="scope-label" for="section-scope">Phạm vi tra cứu</label>
    <select
      id="section-scope"
      class="scope-select"
      :value="sectionId"
      :disabled="!enabled || busy"
      @change="emit('select-section', $event.target.value)"
    >
      <option value="">Toàn bộ tài liệu</option>
      <option v-for="section in sections" :key="section.id" :value="section.id">
        {{ section.title }} · trang {{ section.start_page }}–{{ section.end_page }}
      </option>
    </select>
    <form class="search-form" @submit.prevent="submit">
      <label class="sr-only" for="question">Nhập nội dung cần tìm</label>
      <input id="question" v-model="query" type="search" minlength="2" maxlength="300" placeholder="Ví dụ: TF-IDF dùng để làm gì?" :disabled="!enabled || busy" />
      <button class="button button-dark" type="submit" :disabled="!enabled || busy || query.trim().length < 2">
        {{ busy ? 'Đang tìm…' : 'Tìm câu trả lời' }}
      </button>
    </form>
    <p class="footnote">Mục được nhận diện tự động từ tiêu đề trong PDF. Nếu tài liệu không có tiêu đề rõ, hãy chọn toàn bộ tài liệu.</p>
  </section>
</template>
