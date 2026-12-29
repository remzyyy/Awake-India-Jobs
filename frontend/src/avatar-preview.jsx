import React from 'react'
import { createRoot } from 'react-dom/client'
import AIAvatar from './components/AIAvatar'
const result = { percent: 80, passed: true, review: [{ topic:'Python', text:'Which collection stores unique values?', options:['A list','A set'], correct_answer:1, your_answer:0, correct:false }] }
result.review[0].explain = 'A set keeps only one copy of each value, even when you add it twice.'
result.review.push(
  { topic:'Python', correct:true },
  { topic:'SQL joins', text:'Which join keeps every row from the left table?', options:['Inner join','Left join'], correct_answer:1, your_answer:0, correct:false, explain:'A left join keeps unmatched rows and fills the missing right side with nulls.' },
  { topic:'Python', text:'Which type cannot be changed after creation?', options:['List','Tuple'], correct_answer:1, your_answer:null, correct:false, explain:'A tuple is immutable. A list allows changes to its elements.' }
)
result.percent = 25
result.passed = false
createRoot(document.getElementById('root')).render(<AIAvatar result={result} auto />)
