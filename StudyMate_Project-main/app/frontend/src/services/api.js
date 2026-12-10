async function request(path, options = {}) {
  const response = await fetch(path, options)
  const payload = response.status === 204 ? null : await response.json()

  if (!response.ok) {
    const detail = payload?.detail
    throw new Error(typeof detail === 'string' ? detail : 'Không thể kết nối với StudyMate API.')
  }
  return payload
}

export function getDocuments() {
  return request('/api/documents')
}

export function uploadDocuments(files) {
  const body = new FormData()
  files.forEach((file) => body.append('files', file))
  return request('/api/documents', { method: 'POST', body })
}

export function removeDocument(documentId) {
  return request(`/api/documents/${encodeURIComponent(documentId)}`, { method: 'DELETE' })
}

export function searchDocument(documentId, query, sectionId = '') {
  return request(`/api/documents/${encodeURIComponent(documentId)}/search`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ query, limit: 5, section_id: sectionId || null }),
  })
}

export function answerDocument(documentId, query, sectionId = '') {
  return request(`/api/documents/${encodeURIComponent(documentId)}/answer`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ query, limit: 3, section_id: sectionId || null }),
  })
}

export function summarizeDocument(documentId, sectionId = '', length = 'short') {
  return request(`/api/documents/${encodeURIComponent(documentId)}/summary`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ section_id: sectionId || null, length }),
  })
}

export function createFlashcards(documentId, sectionId = '') {
  return request(`/api/documents/${encodeURIComponent(documentId)}/study/flashcards`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ section_id: sectionId || null }),
  })
}

export function createQuiz(documentId, sectionId = '') {
  return request(`/api/documents/${encodeURIComponent(documentId)}/study/quizzes`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ section_id: sectionId || null }),
  })
}

export function submitQuiz(documentId, quizId, answers) {
  return request(`/api/documents/${encodeURIComponent(documentId)}/study/quizzes/${encodeURIComponent(quizId)}/submit`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ answers }),
  })
}

export function getQuizHistory(documentId) {
  return request(`/api/documents/${encodeURIComponent(documentId)}/study/history`)
}

export function getWrongAnswers(documentId) {
  return request(`/api/documents/${encodeURIComponent(documentId)}/study/wrong-answers`)
}

export function reviewWrongAnswer(documentId, attemptId, questionId, selectedOptionId) {
  return request(`/api/documents/${encodeURIComponent(documentId)}/study/attempts/${encodeURIComponent(attemptId)}/review/${encodeURIComponent(questionId)}`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ selected_option_id: selectedOptionId }),
  })
}

export function getQAHistory(documentId) {
  return request(`/api/documents/${encodeURIComponent(documentId)}/qa-history`)
}
