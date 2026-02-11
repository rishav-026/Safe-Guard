import { api } from '../api/client'

export type BehaviorEvent = {
  event_type: string
  timestamp: string
  payload: Record<string, any>
}

const nowIso = () => new Date().toISOString()

export class BehaviorSDK {
  private sessionId: string
  private userId: string
  private buffer: BehaviorEvent[] = []
  private flushTimer: number | null = null
  private lastMouse: { x: number; y: number; t: number } | null = null
  private lastScrollY: number | null = null
  private keyDownMap = new Map<string, number>()
  private lastKeyUpAt = new Map<string, number>()
  private boundHandlers: { [key: string]: any } = {}

  constructor(sessionId: string, userId: string) {
    this.sessionId = sessionId
    this.userId = userId
  }

  setSession(sessionId: string, userId: string) {
    this.sessionId = sessionId
    this.userId = userId
  }

  setUserId(userId: string) {
    this.userId = userId
  }

  start() {
    this.boundHandlers.mousemove = (evt: MouseEvent) => this.handleMouseMove(evt)
    this.boundHandlers.scroll = () => this.handleScroll()
    this.boundHandlers.focus = () => this.handleFocusChange(true)
    this.boundHandlers.blur = () => this.handleFocusChange(false)

    window.addEventListener('mousemove', this.boundHandlers.mousemove)
    window.addEventListener('scroll', this.boundHandlers.scroll)
    window.addEventListener('focus', this.boundHandlers.focus)
    window.addEventListener('blur', this.boundHandlers.blur)

    this.flushTimer = window.setInterval(() => this.flush(), 3000)
  }

  stop() {
    if (this.boundHandlers.mousemove) {
      window.removeEventListener('mousemove', this.boundHandlers.mousemove)
    }
    if (this.boundHandlers.scroll) {
      window.removeEventListener('scroll', this.boundHandlers.scroll)
    }
    if (this.boundHandlers.focus) {
      window.removeEventListener('focus', this.boundHandlers.focus)
    }
    if (this.boundHandlers.blur) {
      window.removeEventListener('blur', this.boundHandlers.blur)
    }
    if (this.flushTimer) {
      window.clearInterval(this.flushTimer)
      this.flushTimer = null
    }
    this.buffer = []
  }

  handleKeyDown(field: string, key: string) {
    const now = Date.now()
    this.keyDownMap.set(`${field}:${key}`, now)
  }

  handleKeyUp(field: string, key: string) {
    const now = Date.now()
    const keyId = `${field}:${key}`
    const downAt = this.keyDownMap.get(keyId)
    const lastUp = this.lastKeyUpAt.get(field) || now
    const dwellMs = downAt ? now - downAt : 0
    const latencyMs = Math.max(0, now - lastUp)

    this.lastKeyUpAt.set(field, now)
    this.keyDownMap.delete(keyId)

    this.push({
      event_type: 'key',
      timestamp: nowIso(),
      payload: {
        field,
        dwell_ms: dwellMs,
        latency_ms: latencyMs,
        is_backspace: key === 'Backspace' || key === 'Delete'
      }
    })
  }

  trackFieldEdit(field: string) {
    this.push({
      event_type: 'field_edit',
      timestamp: nowIso(),
      payload: { field }
    })
  }

  markSubmit() {
    this.push({
      event_type: 'submit',
      timestamp: nowIso(),
      payload: {}
    })
  }

  private handleMouseMove(evt: MouseEvent) {
    const now = Date.now()
    const current = { x: evt.clientX, y: evt.clientY, t: now }
    if (!this.lastMouse) {
      this.lastMouse = current
      return
    }
    const dt = now - this.lastMouse.t
    if (dt < 40) return

    const dx = current.x - this.lastMouse.x
    const dy = current.y - this.lastMouse.y
    const dist = Math.sqrt(dx * dx + dy * dy)
    const speed = dist / dt

    this.lastMouse = current

    if (dist < 1) return

    this.push({
      event_type: 'mouse_move',
      timestamp: nowIso(),
      payload: { distance: dist, duration_ms: dt, speed }
    })
  }

  private handleScroll() {
    const y = window.scrollY
    if (this.lastScrollY === null) {
      this.lastScrollY = y
      return
    }
    const delta = y - this.lastScrollY
    this.lastScrollY = y

    if (Math.abs(delta) < 5) return

    this.push({
      event_type: 'scroll',
      timestamp: nowIso(),
      payload: {
        delta,
        direction: delta > 0 ? 'down' : 'up'
      }
    })
  }

  private handleFocusChange(focused: boolean) {
    this.push({
      event_type: 'focus_change',
      timestamp: nowIso(),
      payload: { focused }
    })
  }

  private push(event: BehaviorEvent) {
    this.buffer.push(event)
    if (this.buffer.length >= 50) {
      this.flush()
    }
  }

  async flush() {
    if (!this.buffer.length) return
    const payload = {
      session_id: this.sessionId,
      user_id: this.userId,
      events: this.buffer.splice(0)
    }
    try {
      await api.post('/behavior/session-events', payload)
    } catch {
      // swallow errors to keep UX smooth
    }
  }

  async flushNow() {
    await this.flush()
  }
}
