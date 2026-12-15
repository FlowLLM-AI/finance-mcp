for (const [control, panel] of [['source','view'],['route','panel']]) {
  const buttons = document.querySelectorAll(`button[data-${control}]`)
  const panels = document.querySelectorAll(`[data-${panel}]`)
  for (const button of buttons) {
    button.onclick = () => {
      for (const item of buttons) item.setAttribute('aria-pressed', String(item === button))
      for (const item of panels) item.hidden = item.dataset[panel] !== button.dataset[control]
    }
  }
}
