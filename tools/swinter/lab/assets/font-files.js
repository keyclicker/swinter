// The @font-face rules of the lab, from `window.LAB` (`data.js`).
//
// Inter's lab named its fonts here; `swinter lab` writes what the build
// holds into `data.js`, so this file only turns it into CSS.

var fontFamilyName = 'lab-text'
var fontFamilyNameDisplay = 'lab-display'
var fontFamilyNameVar = 'lab-var'

// One variable font serves both sizes: the opsz slider picks the size.
var fontFamilyNameDisplayVar = fontFamilyNameVar

;(()=>{
  let outbuf = []
  function w(s) { outbuf.push(s) }

  function fontFace(family, face) {
    w(`@font-face {`)
    w(`  font-family: '${family}';`)
    w(`  font-style: ${face.italic ? "italic" : "normal"};`)
    w(`  font-weight: ${face.weight};`)
    w(`  font-display: block;`)
    w(`  src: url("${face.url}");`)
    w(`}`)
  }

  for (let face of LAB.static) {
    let family = face.display ? fontFamilyNameDisplay : fontFamilyName
    fontFace(family, face)
  }
  for (let face of LAB.var) {
    fontFace(fontFamilyNameVar, face)
  }

  const fontCSS = document.createElement("style")
  fontCSS.appendChild(document.createTextNode(outbuf.join("\n")))
  document.head.appendChild(fontCSS)
})()
