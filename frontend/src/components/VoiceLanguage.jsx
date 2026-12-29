import { useMemo } from 'react'
import { useFetch } from '../api'

export default function VoiceLanguage({language, setLanguage, live = false, interview = false}) {
  const {data: languages} = useFetch('/voice/languages')
  const options = useMemo(() => Object.entries(languages || {}).map(([code, name]) => {
    if (code === 'hinglish') return [code, name]
    try {
      const native = new Intl.DisplayNames([code], {type:'language'}).of(code)
      return [code, name === native ? name : name + ' - ' + native]
    } catch { return [code, name + ' (' + code + ')'] }
  }).sort((a,b) => a[1].localeCompare(b[1], 'en')), [languages])
  return (
    <label style={{display:'block',marginBottom:10}}>{interview ? 'Gemini Live interview language' : 'Live conversation language'}
      <select disabled={live} value={language} onChange={e => {
        setLanguage(e.target.value)
        localStorage.setItem('liveLanguage', e.target.value)
      }}>
        <option value="auto">{interview ? 'Default - English (India)' : 'Auto - follow my language'}</option>
        {options.map(([code, name]) => <option key={code} value={code}>{name}</option>)}
      </select>
    </label>
  )
}
