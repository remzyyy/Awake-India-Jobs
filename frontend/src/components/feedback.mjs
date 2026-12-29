// Only attach examples when both the question and its answer match the concept.
function exampleFor(q, answer) {
  const key = String(answer).trim().toLowerCase().replace(/^a /, '')
  const examples = [
    ['set', /unique|duplicate/i, 'Imagine you add the same name twice. A list shows it twice. A set shows it only once.'],
    ['tuple', /immutable|cannot be changed/i, 'Say a tuple holds the numbers 3 and 4. To replace 3 with 5, you need a new tuple. With a list, you can change the number directly.'],
    ['left join', /left table|left row/i, 'Imagine you need a list of all your customers, even those who haven’t ordered yet. A left join keeps them on the list. An inner join leaves them out.'],
    ['where', /before grouping/i, 'To count paid orders per city, use WHERE to keep paid orders first. Then group those rows by city.'],
    ['having count(*) > 5', /department/i, 'A department with six employees passes this condition. One with five does not. The count is only known after grouping.'],
    ['justify-content', /main axis/i, 'In a horizontal flex row, justify-content centers items horizontally when set to center. Align-items controls the vertical alignment.'],
    ['<nav>', /navigation/i, 'A screen reader can jump to a navigation landmark. A plain div with a class named nav does not create that landmark.'],
    ['required', /mandatory/i, 'Leave a required email field empty and try to submit. The browser asks you to fill it in before submission.']
  ]
  return examples.find(([value, pattern]) => key === value && pattern.test(q.text))?.[2]
}

function sentence(value) {
  const line = String(value ?? '').trim()
  return !line || /[.!?]$/.test(line) ? line : line + '.'
}

function explain(q, correct) {
  const key = String(correct).trim().toLowerCase()
  if (key === 'left join' && /left table|left row/i.test(q.text))
    return 'A left join keeps every row from the left table. If there’s no match, the columns from the right table show NULL.'
  if (key === 'tuple' && /immutable|cannot be changed/i.test(q.text))
    return 'Once you create a tuple, you can’t replace its items. That’s what “immutable” means here.'
  if (/^(a )?set$/.test(key) && /unique|duplicate/i.test(q.text))
    return 'A set keeps just one copy of each value.'
  return q.explain?.trim()
}

export function feedbackSections(result) {
  const counts = new Map()
  const questions = []
  result.review.forEach((q, index) => {
    const topic = q.topic || result.subject_name || 'General'
    const stats = counts.get(topic) || { topic, total:0, wrong:0, skipped:0, concepts:new Set() }
    counts.set(topic, stats)
    stats.total++
    if (q.correct) return
    const skipped = q.your_answer == null
    stats[skipped ? 'skipped' : 'wrong']++
    if (q.concept && q.concept !== topic) stats.concepts.add(q.concept)
    const number = index + 1
    const chosen = q.options[q.your_answer]
    const correct = q.options[q.correct_answer]
    const answer = skipped ? 'You skipped this one. Let’s work it out together.' : sentence('You chose ' + chosen)
    const explanation = explain(q, correct)
    const example = exampleFor(q, correct)
    const practice = skipped
      ? 'Try answering this one again without looking at the choices.'
      : 'Can you explain why this answer works in your own words?'
    const text = ['Question ' + number + '.', sentence(q.text), answer,
      sentence('The right answer is ' + correct), sentence(explanation), example || (!explanation && practice)]
      .filter(Boolean).join(' ')
    questions.push({ topic, question:q, explanation, example, practice, text,
      title:'Q' + number + ' · ' + topic + (skipped ? ' · Skipped' : ' · Wrong') })
  })
  const topics = [...counts.values()].filter(t => t.wrong + t.skipped)
    .sort((a,b) => (b.wrong+b.skipped)/b.total - (a.wrong+a.skipped)/a.total)
  const score = 'You scored ' + result.percent + ' percent.'
  if (!questions.length) return [{ title:'Overview', text:score + ' Excellent work! You answered every question correctly.', topics }]
  const weak = topics.filter(t => result.weak?.includes(t.topic) ?? (t.wrong+t.skipped > t.total/2))
  const areas = new Intl.ListFormat('en-IN').format(weak.map(t => t.topic))
  const intro = score + ' ' + (weak.length === 1 ? 'Your weakest area is ' + areas + '.'
    : weak.length ? 'Your weakest areas are ' + areas + '.' : 'Here’s what you can practise.')
  for (const t of topics) {
    const missed = [t.wrong && t.wrong + ' wrong', t.skipped && t.skipped + ' skipped'].filter(Boolean).join(' and ')
    t.summary = (t.total-t.wrong-t.skipped) + ' out of ' + t.total + ' correct, ' + missed + '.'
    t.focus = [...t.concepts].join(', ')
  }
  const transition = topics.some(t => t.wrong)
    ? "Let's review the questions you got wrong."
    : "Let's review the questions you skipped."
  return [{ title:'Overview', text:intro + ' ' + transition, topics }, ...topics.flatMap(t => questions.filter(q => q.topic === t.topic))]
}
