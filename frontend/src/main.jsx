import React, { useState } from 'react'
import { createRoot } from 'react-dom/client'
import { Provider, useDispatch, useSelector } from 'react-redux'
import { applyAnalysis, setRaw, setStatus, store } from './store'
import './styles.css'
import './commit-notification.css'
import './saved-record.css'

const API = 'http://localhost:8000'
const fields = [
  ['1. Origin & Customer Details', [['Complaint Source', 'complaint_source'], ['Customer Name', 'customer_name']]],
  ['2. Product & Batch Identification', [['Product Name (API/FDF)', 'product_name'], ['Product Strength', 'product_strength_grade'], ['Batch / Lot Number', 'batch_lot_number'], ['Affected Quantity', 'quantity_affected'], ['Manufacturing Date', 'manufacturing_date'], ['Expiry Date', 'expiry_date']]],
  ['3. Facility & Material Impact', [['Originating Site Block', 'originating_site_block'], ['Impacted Non-Product Materials (NPM)', 'impacted_non_product_materials']]],
  ['4. Defect Analysis', [['Complaint Category', 'complaint_category'], ['Complaint Description', 'detailed_complaint_description']]],
]

function App() {
  const dispatch = useDispatch()
  const { form, rawSource, assessment, status, message } = useSelector((state) => state.complaint)
  const [prompt, setPrompt] = useState('')
  const [lastSaved, setLastSaved] = useState(null)
  const [chat, setChat] = useState([{ role: 'assistant', text: 'Ready to process new complaints. Paste the customer complaint and I will extract the facts, populate the controlled form, and generate an initial risk assessment.' }])

  const send = async () => {
    if (!prompt.trim() || status === 'analyzing') return
    const sent = prompt.trim()
    setChat((items) => [...items, { role: 'user', text: sent }])
    setPrompt('')
    dispatch(setStatus({ status: 'analyzing' }))
    try {
      const response = await fetch(`${API}/api/copilot/message`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: sent, current_fields: form }),
      })
      if (!response.ok) throw new Error('Copilot request failed')
      const output = await response.json()
      dispatch(setRaw(sent))
      dispatch(applyAnalysis(output))
      setChat((items) => [...items, { role: 'assistant', text: output.reply }])
    } catch {
      dispatch(setStatus({ status: 'error', message: 'Unable to reach the AI service. Confirm the FastAPI server is running.' }))
      setChat((items) => [...items, { role: 'assistant', text: 'I could not process that request. Please try again.' }])
    }
  }

  const commit = async () => {
    if (!assessment || status === 'saving') return
    dispatch(setStatus({ status: 'saving' }))
    try {
      const response = await fetch(`${API}/api/complaints`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ...form, raw_source: rawSource }),
      })
      if (!response.ok) throw new Error('Save request failed')
      const saved = await response.json()
      setLastSaved(saved)
      dispatch(setStatus({ status: 'saved', message: 'Saved successfully — Complaint Registered' }))
    } catch {
      dispatch(setStatus({ status: 'error', message: 'Unable to save the complaint. Confirm the FastAPI server is running.' }))
    }
  }

  const value = (key) => form[key] || 'Awaiting AI extraction…'

  return <div className="screen">
    <section className="ledger">
      <div className="ledger-head"><div><h1>Log Customer Complaint</h1><p>API & FDF Quality Assurance Module</p></div><span className={assessment ? 'ready' : 'pending'}>{assessment ? '● Ready to Commit' : 'Pending Triage'}</span></div>
      {fields.map(([title, items]) => <div className="field-section" key={title}><h3>{title}</h3><div className="field-grid">{items.map(([label, key]) => <label key={key} className={key === 'detailed_complaint_description' || key === 'complaint_category' ? 'full' : ''}>{label}{key === 'detailed_complaint_description' ? <textarea readOnly value={form[key] || 'AI will synthesize the complaint into a formal QMS description…'} /> : <input readOnly value={value(key)} />}</label>)}</div></div>)}
      {assessment && <div className="risk-card"><h3>♢ AI copilot risk assessment</h3><div className="field-grid"><label>Severity (Suggested)<input readOnly value={assessment.risk_level === 'High' ? 'Major' : assessment.risk_level} /></label><label>Suggested Next Action<input readOnly value={form.suggested_next_action} /></label><label className="full">Initial Risk Assessment<input readOnly value={form.initial_risk_assessment} /></label></div></div>}
      <button className="commit" disabled={!assessment || status === 'saving'} onClick={commit}>{status === 'saving' ? 'Committing…' : 'Commit to QMS Ledger'}</button>
      {lastSaved && <section className="saved-record"><h3>Latest saved database record</h3><p><b>Complaint Number:</b> {lastSaved.complaint_number} <span>•</span> <b>Database ID:</b> {lastSaved.id}</p><div className="saved-record-grid"><div><small>Product</small>{lastSaved.product_name || 'Not provided'}</div><div><small>Strength</small>{lastSaved.product_strength_grade || 'Not provided'}</div><div><small>Batch / Lot</small>{lastSaved.batch_lot_number || 'Not provided'}</div><div><small>Affected Quantity</small>{lastSaved.quantity_affected || 'Not provided'}</div><div><small>Severity</small>{lastSaved.initial_severity}</div><div><small>Saved At</small>{new Date(lastSaved.created_at).toLocaleString()}</div></div></section>}
      {message && <p className="toast">{message}</p>}
    </section>
    <aside className="copilot"><header><b>♛ AIVOA Copilot</b><small>Paste a complaint or use natural language to correct extracted facts.</small><i>●</i></header><div className="conversation">{chat.map((item, index) => <div className={`bubble-row ${item.role}`} key={index}><span className="icon">{item.role === 'assistant' ? 'ϟ' : '♙'}</span><div className="bubble">{item.text}</div></div>)}{status === 'analyzing' && <div className="bubble-row assistant"><span className="icon">ϟ</span><div className="bubble thinking">Extracting complaint facts and recalculating risk assessment…</div></div>}</div><div className="composer"><input value={prompt} onChange={(event) => setPrompt(event.target.value)} onKeyDown={(event) => event.key === 'Enter' && send()} placeholder="Type a message or paste a complaint…" /><button onClick={send}>✓</button><small>POWERED BY LANGGRAPH</small></div></aside>
  </div>
}

createRoot(document.getElementById('root')).render(<Provider store={store}><App /></Provider>)
