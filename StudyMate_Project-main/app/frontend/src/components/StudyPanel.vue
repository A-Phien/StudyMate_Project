<script setup>
import { computed, ref, watch, onMounted } from 'vue'
import { createFlashcards, createQuiz, submitQuiz, getQuizHistory, getWrongAnswers, reviewWrongAnswer } from '../services/api'

const props = defineProps({
  documentId: { type: String, default: '' },
  filename: { type: String, default: '' },
  sections: { type: Array, default: () => [] },
})

const mode = ref('flashcards')
const sectionId = ref('')
const busy = ref(false)
const error = ref('')
const cards = ref([])
const cardIndex = ref(0)
const revealed = ref(false)
const quiz = ref(null)
const selections = ref({})
const quizResult = ref(null)
const wrongBank = ref([])
const history = ref([])
const historyLoading = ref(false)
const historyError = ref('')
const reviewIndex = ref(0)
const reviewSelection = ref('')
const reviewResult = ref(null)

const topicTitle = computed(() => {
  if (!sectionId.value) return 'Toàn bộ tài liệu'
  return props.sections.find((section) => section.id === sectionId.value)?.title || 'Chủ đề đã chọn'
})
const currentCard = computed(() => cards.value[cardIndex.value] || null)
const topicWrongAnswers = computed(() => wrongBank.value.filter((item) => {
  return !sectionId.value || item.section_id === sectionId.value
}))
const reviewItem = computed(() => topicWrongAnswers.value.length
  ? topicWrongAnswers.value[reviewIndex.value % topicWrongAnswers.value.length]
  : null)

const topicHistory = computed(() => history.value.filter(item => !sectionId.value || item.section_id === sectionId.value))

async function refreshProgress() {
  historyLoading.value = true
  historyError.value = ''
  try {
    const [attempts, wrong] = await Promise.all([getQuizHistory(props.documentId), getWrongAnswers(props.documentId)])
    history.value = attempts
    wrongBank.value = wrong
  } catch (exception) {
    historyError.value = exception.message
  } finally {
    historyLoading.value = false
  }
}
onMounted(refreshProgress)

function clearGeneratedContent() {
  cards.value = []
  cardIndex.value = 0
  revealed.value = false
  quiz.value = null
  selections.value = {}
  quizResult.value = null
  reviewIndex.value = 0
  reviewSelection.value = ''
  reviewResult.value = null
  error.value = ''
}

watch(() => props.documentId, () => {
  sectionId.value = ''
  clearGeneratedContent()
  history.value = []
  wrongBank.value = []
  refreshProgress()
})
watch(sectionId, clearGeneratedContent)

async function makeFlashcards() {
  if (!props.documentId) return
  busy.value = true
  error.value = ''
  clearGeneratedContent()
  try {
    const response = await createFlashcards(props.documentId, sectionId.value)
    cards.value = response.cards
  } catch (exception) {
    error.value = exception.message
  } finally {
    busy.value = false
  }
}

async function makeQuiz() {
  if (!props.documentId) return
  busy.value = true
  error.value = ''
  clearGeneratedContent()
  try {
    quiz.value = await createQuiz(props.documentId, sectionId.value)
  } catch (exception) {
    error.value = exception.message
  } finally {
    busy.value = false
  }
}

function showPreviousCard() {
  if (!cards.value.length) return
  cardIndex.value = (cardIndex.value - 1 + cards.value.length) % cards.value.length
  revealed.value = false
}

function showNextCard() {
  if (!cards.value.length) return
  cardIndex.value = (cardIndex.value + 1) % cards.value.length
  revealed.value = false
}

async function gradeQuiz() {
  if (!quiz.value) return
  if (Object.keys(selections.value).length !== quiz.value.questions.length) {
    error.value = 'Hãy chọn đáp án cho tất cả câu hỏi trước khi nộp.'
    return
  }
  busy.value = true
  error.value = ''
  try {
    const response = await submitQuiz(props.documentId, quiz.value.quiz_id, selections.value)
    quizResult.value = response
    await refreshProgress()
  } catch (exception) {
    error.value = exception.message
  } finally {
    busy.value = false
  }
}

async function gradeReview() {
  if (!reviewItem.value || !reviewSelection.value || busy.value) return
  const item = reviewItem.value
  busy.value = true
  error.value = ''
  try {
    const result = await reviewWrongAnswer(props.documentId, item.attempt_id, item.id, reviewSelection.value)
    reviewResult.value = { item: result, isCorrect: result.is_correct }
    if (result.is_correct) {
      wrongBank.value = wrongBank.value.filter(saved => !(saved.attempt_id === item.attempt_id && saved.id === item.id))
    }
    await refreshProgress()
  } catch (exception) {
    error.value = exception.message
  } finally {
    busy.value = false
  }
}

function nextReview() {
  if (!reviewResult.value) return
  if (!reviewResult.value.isCorrect && topicWrongAnswers.value.length) reviewIndex.value += 1
  else if (reviewIndex.value >= topicWrongAnswers.value.length) reviewIndex.value = 0
  reviewSelection.value = ''
  reviewResult.value = null
}

function chooseMode(nextMode) {
  mode.value = nextMode
  error.value = ''
  reviewResult.value = null
  reviewSelection.value = ''
}
</script>

<template>
  <section class="panel study-panel">
    <div class="section-heading">
      <div>
        <p class="eyebrow">ÔN TẬP CÙNG GEMINI</p>
        <h2>Flashcard &amp; Quiz</h2>
      </div>
      <span class="step-number">05</span>
    </div>

    <label class="scope-label" for="study-topic">Chủ đề ôn tập</label>
    <select id="study-topic" v-model="sectionId" class="scope-select" :disabled="busy">
      <option value="">Toàn bộ tài liệu</option>
      <option v-for="section in sections" :key="section.id" :value="section.id">
        {{ section.title }} · trang {{ section.start_page }}–{{ section.end_page }}
      </option>
    </select>

    <div class="study-tabs" role="tablist" aria-label="Chức năng ôn tập">
      <button :class="{ active: mode === 'flashcards' }" type="button" :disabled="busy" @click="chooseMode('flashcards')">Flashcard</button>
      <button :class="{ active: mode === 'quiz' }" type="button" :disabled="busy" @click="chooseMode('quiz')">Quiz</button>
      <button :class="{ active: mode === 'review' }" type="button" :disabled="busy" @click="chooseMode('review')">
        Câu sai <span v-if="topicWrongAnswers.length">{{ topicWrongAnswers.length }}</span>
      </button>
      <button :class="{ active: mode === 'history' }" type="button" :disabled="busy" @click="chooseMode('history')">Lịch sử ({{ topicHistory.length }})</button>
    </div>
    <p class="study-progress">{{ topicWrongAnswers.length }} câu cần ôn lại · {{ topicHistory.length }} lần nộp quiz</p>
    <p v-if="historyLoading" class="footnote">Đang tải tiến độ…</p>
    <p v-if="historyError" class="study-error">{{ historyError }} <button type="button" :disabled="historyLoading || busy" @click="refreshProgress">Tải lại</button></p>

    <p v-if="error" class="study-error" role="alert">{{ error }}</p>

    <div v-if="mode === 'flashcards'" class="study-content">
      <div v-if="!cards.length" class="study-intro">
        <p>Tạo 6 thẻ hỏi–đáp cho <strong>{{ topicTitle }}</strong>. Mỗi thẻ kèm trang nguồn.</p>
        <button class="button button-primary" type="button" :disabled="busy" @click="makeFlashcards">
          {{ busy ? 'Đang tạo thẻ…' : 'Tạo flashcard' }}
        </button>
        <p class="footnote">Gemini chỉ được gọi một lần để tạo cả bộ thẻ.</p>
      </div>
      <template v-else>
        <p class="study-progress">Thẻ {{ cardIndex + 1 }} / {{ cards.length }} · {{ topicTitle }}</p>
        <button class="flashcard" type="button" :aria-label="revealed ? 'Mặt sau flashcard' : 'Lật flashcard để xem đáp án'" @click="revealed = !revealed">
          <span class="eyebrow">{{ revealed ? 'MẶT SAU · CÂU TRẢ LỜI' : 'MẶT TRƯỚC · CÂU HỎI' }}</span>
          <span class="flashcard-text">{{ revealed ? currentCard.back : currentCard.front }}</span>
          <span class="flashcard-hint">{{ revealed ? 'Nhấn để xem lại câu hỏi' : 'Nhấn để lật thẻ' }}</span>
        </button>
        <div v-if="revealed" class="study-citations">
          <span v-for="(source, index) in currentCard.sources" :key="`${source.filename}-${source.page}-${index}`" class="page-badge">
            {{ source.filename }} · trang {{ source.page }}
          </span>
        </div>
        <div class="study-pager">
          <button class="button button-light" type="button" @click="showPreviousCard">Trước</button>
          <button class="button button-dark" type="button" @click="showNextCard">Tiếp</button>
        </div>
      </template>
    </div>

    <div v-else-if="mode === 'quiz'" class="study-content">
      <div v-if="!quiz" class="study-intro">
        <p>Tạo 5 câu trắc nghiệm cho <strong>{{ topicTitle }}</strong>. Đáp án và giải thích chỉ hiện sau khi nộp.</p>
        <button class="button button-primary" type="button" :disabled="busy" @click="makeQuiz">
          {{ busy ? 'Đang tạo quiz…' : 'Tạo quiz' }}
        </button>
        <p class="footnote">Gemini tạo cả bộ trong một lần gọi; nộp bài được chấm ở backend, không gọi thêm Gemini.</p>
      </div>
      <template v-else-if="!quizResult">
        <p class="study-progress">{{ quiz.topic_title }} · {{ quiz.questions.length }} câu</p>
        <fieldset v-for="(question, questionIndex) in quiz.questions" :key="question.id" class="quiz-question">
          <legend><strong>{{ questionIndex + 1 }}.</strong> {{ question.question }}</legend>
          <label v-for="option in question.options" :key="option.id" class="quiz-option" :class="{ selected: selections[question.id] === option.id }">
            <input v-model="selections[question.id]" type="radio" :name="`${quiz.quiz_id}-${question.id}`" :value="option.id" />
            <span><strong>{{ option.id }}.</strong> {{ option.text }}</span>
          </label>
        </fieldset>
        <button class="button button-primary" type="button" :disabled="busy" @click="gradeQuiz">{{ busy ? 'Đang chấm…' : 'Nộp bài' }}</button>
      </template>
      <template v-else>
        <div class="quiz-score">Bạn đúng <strong>{{ quizResult.correct_count }}/{{ quizResult.total }}</strong> câu</div>
        <article v-for="(item, index) in quizResult.results" :key="item.id" class="quiz-result" :class="item.is_correct ? 'correct' : 'incorrect'">
          <p class="quiz-result-question"><strong>{{ index + 1 }}. {{ item.question }}</strong></p>
          <p>{{ item.is_correct ? 'Bạn đã chọn đúng.' : `Đáp án đúng: ${item.correct_option_id}. ${item.correct_option}` }}</p>
          <p class="quiz-explanation">{{ item.explanation }}</p>
          <div class="study-citations">
            <span v-for="(source, sourceIndex) in item.sources" :key="`${item.id}-${sourceIndex}`" class="page-badge">
              {{ source.filename }} · trang {{ source.page }}
            </span>
          </div>
        </article>
        <p v-if="quizResult.results.some((item) => !item.is_correct)" class="footnote">Câu sai đã được lưu vào tiến độ của tài liệu.</p>
        <button class="button button-light" type="button"  :disabled="busy" @click="makeQuiz">Tạo bộ quiz khác</button>
      </template>
    </div>

    <div v-else-if="mode === 'history'" class="study-content">
      <div v-if="!historyLoading && !topicHistory.length" class="empty-state">Chưa có lần nộp quiz nào.</div>
      <details v-for="attempt in topicHistory" :key="attempt.attempt_id" class="quiz-result">
        <summary><strong>{{ attempt.correct_count }}/{{ attempt.total }} câu</strong> · {{ attempt.topic_title }} · {{ new Date(attempt.submitted_at).toLocaleString('vi-VN') }}</summary>
        <article v-for="item in attempt.results" :key="item.id" class="quiz-result" :class="item.is_correct ? 'correct' : 'incorrect'">
          <p><strong>{{ item.question }}</strong></p>
          <p>Bạn chọn: {{ item.selected_option_id }}. {{ item.options.find(option => option.id === item.selected_option_id)?.text }}</p>
          <p>Đáp án: {{ item.correct_option_id }}. {{ item.correct_option }}</p>
          <p>{{ item.explanation }}</p>
          <p v-if="item.reviewed_at" class="footnote">Đã ôn lại đúng.</p>
          <span v-for="(source, i) in item.sources" :key="i" class="page-badge">{{ source.filename }} · trang {{ source.page }}</span>
        </article>
      </details>
    </div>
    <div v-else class="study-content">
      <p class="study-progress">Câu sai được lưu theo tài liệu trên backend; trả lời đúng để gỡ khỏi danh sách cần ôn.</p>
      <div v-if="!reviewItem && !reviewResult" class="empty-state">Chưa có câu sai cần ôn trong chủ đề này.</div>
      <template v-else-if="reviewResult">
        <article class="review-feedback" :class="reviewResult.isCorrect ? 'correct' : 'incorrect'">
          <p><strong>{{ reviewResult.item.question }}</strong></p>
          <p>{{ reviewResult.isCorrect ? 'Chính xác, câu này đã được gỡ khỏi danh sách.' : `Đáp án đúng: ${reviewResult.item.correct_option_id}. ${reviewResult.item.correct_option}` }}</p>
          <p>{{ reviewResult.item.explanation }}</p>
          <div class="study-citations">
            <span v-for="(source, index) in reviewResult.item.sources" :key="index" class="page-badge">{{ source.filename }} · trang {{ source.page }}</span>
          </div>
        </article>
        <button class="button button-dark" type="button" @click="nextReview">Tiếp tục ôn</button>
      </template>
      <template v-else-if="reviewItem">
        <p class="study-progress">Câu {{ reviewIndex % topicWrongAnswers.length + 1 }} / {{ topicWrongAnswers.length }} · {{ reviewItem.topic_title }}</p>
        <fieldset class="quiz-question">
          <legend>{{ reviewItem.question }}</legend>
          <label v-for="option in reviewItem.options" :key="option.id" class="quiz-option" :class="{ selected: reviewSelection === option.id }">
            <input v-model="reviewSelection" type="radio" name="wrong-review" :value="option.id" />
            <span><strong>{{ option.id }}.</strong> {{ option.text }}</span>
          </label>
        </fieldset>
        <button class="button button-primary" type="button" :disabled="!reviewSelection || busy" @click="gradeReview">Kiểm tra đáp án</button>
      </template>
    </div>
  </section>
</template>
