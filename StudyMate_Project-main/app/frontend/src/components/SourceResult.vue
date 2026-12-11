<script setup>
defineProps({
  question: { type: String, default: '' },
  answer: { type: String, default: '' },
  results: { type: Array, default: () => [] },
})
</script>

<template>
  <section v-if="question" class="results-section">
    <div class="results-heading">
      <div>
        <p class="eyebrow">CÂU HỎI CỦA BẠN</p>
        <h2>{{ question }}</h2>
      </div>
    </div>
    <div class="answer-card">
      <p class="eyebrow">CÂU TRẢ LỜI</p>
      <p class="answer-text">{{ answer }}</p>
    </div>
    <div v-if="results.length" class="sources-heading">
      <h3>Nguồn tham khảo</h3>
      <span class="result-total">{{ results.length }} nguồn</span>
    </div>
    <article v-for="(result, index) in results" :key="`${result.filename}-${result.page}-${index}`" class="source-card">
      <div class="source-meta">
        <span class="source-index">{{ String(index + 1).padStart(2, '0') }}</span>
        <strong>{{ result.filename }}</strong>
        <span v-if="result.section" class="section-badge">{{ result.section }}</span>
        <span class="page-badge">Trang {{ result.page }}</span>
      </div>
      <p>{{ result.text }}</p>
    </article>
  </section>
</template>
