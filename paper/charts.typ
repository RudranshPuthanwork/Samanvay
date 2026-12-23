// Charts for the report, drawn from the data files and nothing else.

#let ink = rgb("#15181b")
#let soft = rgb("#5f666e")
#let faint = rgb("#d5d1c9")
#let amber = rgb("#b07a1c")
#let green = rgb("#2e6b46")
#let blue = rgb("#486178")
#let red = rgb("#962e22")

#let signed(v, digits: 2) = {
  if digits == 0 { return (if v < 0 { "−" } else { "+" }) + str(calc.round(calc.abs(v))) }
  let text = str(calc.round(calc.abs(v), digits: digits))
  let parts = text.split(".")
  let tail = if parts.len() > 1 { parts.at(1) } else { "" }
  while tail.len() < digits { tail += "0" }
  (if v < 0 { "−" } else { "+" }) + parts.at(0) + "." + tail
}
#let fixed(v, digits: 2) = signed(v, digits: digits).trim("+", at: start)
#let percent(v, digits: 0) = [#calc.round(100 * v, digits: digits)~%]
#let thousands(n) = if n < 1000 { str(n) } else {
  let rest = str(calc.rem(n, 1000))
  while rest.len() < 3 { rest = "0" + rest }
  str(calc.quo(n, 1000)) + "," + rest
}

/// Mean paired differences with their intervals, one block for each group.
#let forest(groups, width: 100%) = layout(size => {
  let w = size.width
  let (margin, figures, row) = (90pt, 78pt, 11pt)
  let rows = groups.map(g => g.rows).flatten()
  let low = calc.min(0, ..rows.map(r => r.low))
  let high = calc.max(0.5, ..rows.map(r => r.high))
  let span = high - low
  let x(v) = margin + (v - low + 0.03 * span) / (1.06 * span) * (w - margin - figures)
  let step = (0.25, 0.5, 1, 2, 5).find(s => span / s <= 4.5)
  if step == none { step = 10 }
  let height = row * (rows.len() + groups.len()) + 24pt
  block(width: w, height: height, {
    set text(size: 7pt)
    let first = calc.ceil(low / step)
    for i in range(first, calc.floor(high / step) + 1) {
      let at = x(i * step)
      place(line(start: (at, 0pt), end: (at, height - 24pt), stroke: 0.4pt + if i == 0 { soft } else { faint }))
      place(dx: at - 15pt, dy: height - 21pt, box(width: 30pt, align(center, text(fill: soft, if i == 0 { "0" } else {
        signed(i * step, digits: if step == 0.25 { 2 } else if step < 1 { 1 } else { 0 })
      }))))
    }
    let y = 0pt
    for group in groups {
      place(dy: y + 2pt, strong(group.name))
      y += row
      for r in group.rows {
        let colour = if r.high < 0 { red } else if r.low > 0 { ink } else { soft }
        place(dx: 6pt, dy: y + 2pt, r.name)
        place(line(start: (x(r.low), y + 5pt), end: (x(r.high), y + 5pt), stroke: 1.2pt + colour))
        place(dx: x(r.mean) - 2pt, dy: y + 3pt, rect(width: 4pt, height: 4pt, fill: colour))
        place(dx: w - figures, dy: y + 2pt, box(width: figures, align(right)[#signed(r.mean) [#signed(r.low), #signed(r.high)]]))
        y += row
      }
    }
    place(dy: height - 10pt, box(width: w, align(center, text(fill: soft)[Aid per mission, SAMANVAY minus the other planner])))
  })
})

/// The answer of the rule for every place the second plan could be.
#let verdicts(data) = layout(size => {
  let (w, margin, h) = (size.width, 24pt, 130pt)
  let (rows, columns) = (data.aids.len(), data.risks.len())
  let (cw, ch) = ((w - margin) / columns, h / rows)
  let fills = (
    ask: amber.lighten(35%),
    fact_switch: green.lighten(35%),
    fact_keep: faint.lighten(40%),
    policy_switch: blue.lighten(30%),
    policy_keep: blue.lighten(75%),
  )
  block(width: w, height: h + 24pt, {
    set text(size: 7pt)
    for (i, line) in data.map.enumerate() {
      for (j, kind) in line.enumerate() {
        place(dx: margin + j * cw, dy: h - (i + 1) * ch, rect(width: cw + 0.2pt, height: ch + 0.2pt, fill: fills.at(kind)))
      }
    }
    let x(risk) = margin + (risk * 64 + 0.5) * cw
    let y(aid) = h - ((aid - data.aids.first()) / 0.075 + 0.5) * ch
    place(dx: x(data.current.at(1)) - 4pt, dy: y(data.current.at(0)) - 4pt, rect(width: 8pt, height: 8pt, stroke: 1pt + ink))
    place(dx: margin + 6pt, dy: 6pt)[switch]
    place(dx: margin + 14.5 * cw, dy: 6pt)[ask]
    place(dx: margin + 0.7 * cw, dy: h - 14pt)[ask]
    place(dx: margin + 9 * cw, dy: h - 14pt)[keep the current plan]
    for j in (0, 8, 16) {
      place(dx: x(j / 64) - 15pt, dy: h + 3pt, box(width: 30pt, align(center, text(fill: soft, percent(j / 64)))))
    }
    for i in (0, 8, 16) {
      place(dy: y(data.aids.at(i)) - 3pt, box(width: margin - 4pt, align(right, text(fill: soft, fixed(data.aids.at(i), digits: 1)))))
    }
    place(dx: margin, dy: h + 14pt, box(width: w - margin, align(center, text(fill: soft)[Across: risk of losing an agent. Up: expected aid.])))
  })
})

/// Differences between two plans, future by future, and the two intervals.
#let futures(data) = layout(size => {
  let (w, h) = (size.width, 88pt)
  let differences = data.aid.at(1).zip(data.aid.at(0)).map(((a, b)) => a - b)
  let bars = (
    ("Same futures", data.difference, data.shared, ink),
    ("Separate futures", data.separate_difference, data.separate, blue),
  )
  let reach = 1.05 * calc.max(..differences.map(calc.abs), ..bars.map(b => b.at(2).map(calc.abs)).flatten())
  let x(v) = w / 2 + v / reach * w / 2
  block(width: w, height: h, {
    set text(size: 7pt)
    for v in (-2, -1, 0, 1, 2) {
      if calc.abs(v) < reach {
        place(line(start: (x(v), 0pt), end: (x(v), h - 10pt), stroke: 0.4pt + if v == 0 { soft } else { faint }))
        place(dx: x(v) - 10pt, dy: h - 8pt, box(width: 20pt, align(center, text(fill: soft, if v == 0 { "0" } else { signed(v, digits: 0) }))))
      }
    }
    for (i, d) in differences.enumerate() {
      place(dx: x(d) - 0.5pt, dy: 1pt + calc.rem(i * 37, 26) * 1pt, rect(width: 1pt, height: 5pt, fill: soft))
    }
    for (i, (name, mean, (low, high), colour)) in bars.enumerate() {
      let y = 38pt + 20pt * i
      place(dy: y)[#name: #signed(mean) [#signed(low), #signed(high)]]
      place(line(start: (x(low), y + 12pt), end: (x(high), y + 12pt), stroke: 1.4pt + colour))
      place(dx: x(mean) - 2pt, dy: y + 10pt, rect(width: 4pt, height: 4pt, fill: colour))
    }
  })
})

/// How a mission second flows through the program.
#let architecture = {
  set text(size: 7.5pt)
  let part(title, body, colour: ink) = rect(width: 100%, stroke: 0.6pt + colour, inset: 5pt, align(left)[*#title* \ #body])
  let label(body) = align(center + horizon, text(fill: soft, size: 7pt, body))
  grid(
    columns: (1fr, 34pt, 1.25fr, 34pt, 1.25fr, 34pt, 1fr),
    row-gutter: 6pt,
    part("Simulator", [Holds the truth: survivors, damage, smoke, batteries]),
    label([messages →]),
    part("Belief", [Chances per cell, last known agents, known smoke, tasks]),
    label([tasks →]),
    part("Auction (W2)", [Regret insertion; candidate plans: keep, repair, re-plan, avoid smoke]),
    label([plans →]),
    part("Foresight (W4)", [64 shared futures, intervals, who decides]),
    part("Routes (W3)", [Leases, relay post, message budget], colour: blue),
    label([← orders]),
    part("Shield (W5)", [Six hard limits, 60 s ahead. Shares no code with the planner], colour: red),
    label([← choice]),
    part("Commander", [Answers questions of value, sets standing policies, may order anything the shield allows], colour: amber),
    label([← asks]),
    part("Record (W6)", [Reasons from templates, hash chain, signature, replay], colour: green),
  )
}
