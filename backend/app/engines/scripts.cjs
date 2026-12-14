// One bounded parser worker. No project compiler host, filesystem resolution, plugins or emit.
const ts = require("typescript")
const input = JSON.parse(require("node:fs").readFileSync(0, "utf8"))
const out = { nodes: [], refs: [], issues: [], limited: false }
const literal = n => n && ts.isStringLiteralLike(n) && n.text.length <= 250 && !/[\x00-\x1f]/.test(n.text) ? n.text : null
const name = n => n && ts.isIdentifier(n) && n.text.length <= 120 ? n.text : ""
const has = (n,k) => n.modifiers?.some(m => m.kind === k)
const kinds = {JSX:ts.ScriptKind.JSX, TSX:ts.ScriptKind.TSX, TypeScript:ts.ScriptKind.TS, JavaScript:ts.ScriptKind.JS}
function parse(path, text, language) {
  const id = language + ":" + path
  const file = ts.createSourceFile(path, text, ts.ScriptTarget.Latest, true, kinds[language])
  function location(n) {
    const start = file.getLineAndCharacterOfPosition(n.getStart(file))
    const end = file.getLineAndCharacterOfPosition(n.end)
    return {path, line:start.line+1, column:start.character+1, end:end.line+1, endColumn:end.character+1}
  }
  const nodes = new Map(), refs = [], bindings = new Map(), shadow = new Set()
  const module = {id, language, module:id, path, label:path.split("/").pop(), kind:"module",
    line:1, end:file.getLineAndCharacterOfPosition(file.end).line+1, column:1}
  nodes.set(id,module)
  if (file.parseDiagnostics.length) {
    const d = file.parseDiagnostics[0]
    out.issues.push({path,line:file.getLineAndCharacterOfPosition(d.start ?? 0).line+1,message:"Syntax error TS"+d.code})
    out.nodes.push(module)
    return
  }
  let visits = 0
  function ref(n,source,kind,target) {
    if (refs.length + out.refs.length >= 6500) {out.limited=true; return}
    refs.push({...location(n),source,kind,target})
  }
  const aliases = new Map(), jsxOwners = new Set()
  const express = new Set(), routers = new Set(), axios = new Set()
  function bind(local,spec,symbol) {
    if (!local || !spec) return
    bindings.set(local,[spec,symbol])
    if (spec==="express" && ["default","*"].includes(symbol)) express.add(local)
    if (spec==="axios" && ["default","*"].includes(symbol)) axios.add(local)
  }
  function walk(n,scope,depth) {
    if (++visits>12000 || depth>140) throw Error("complex")
    if (out.nodes.length+nodes.size>=2200) { out.limited=true;return }
    if (ts.isJsxElement(n) || ts.isJsxSelfClosingElement(n) || ts.isJsxFragment(n)) jsxOwners.add(scope)
    if (ts.isExportDeclaration(n) && !n.moduleSpecifier && n.exportClause && ts.isNamedExports(n.exportClause)) {
      for (const el of n.exportClause.elements) aliases.set(name(el.propertyName||el.name),name(el.name))
    }
    if (ts.isBinaryExpression(n) && n.operatorToken.kind===ts.SyntaxKind.EqualsToken && scope===id) {
      const left=n.left.getText(file)
      if (left==="module.exports" && ts.isObjectLiteralExpression(n.right)) {
        for (const p of n.right.properties) {
          if (ts.isShorthandPropertyAssignment(p)) aliases.set(name(p.name),name(p.name))
          if (ts.isPropertyAssignment(p)) aliases.set(name(p.initializer),name(p.name))
        }
      } else if (/^(?:module\.)?exports\.[\w$]+$/.test(left)) aliases.set(name(n.right),left.split(".").at(-1))
    }
    if (ts.isImportDeclaration(n) || ts.isExportDeclaration(n)) {
      const spec=literal(n.moduleSpecifier)
      if (spec) ref(n,id,"import",spec)
      const clause=n.importClause
      if (clause) {
        bind(name(clause.name),spec,"default")
        const b=clause.namedBindings
        if (b && ts.isNamespaceImport(b)) bind(name(b.name),spec,"*")
        else for (const item of b?.elements ?? []) bind(name(item.name),spec,name(item.propertyName||item.name))
      }
    }
    if (ts.isVariableDeclaration(n) && n.initializer && ts.isCallExpression(n.initializer)) {
      const call=n.initializer, callee=name(call.expression)
      if (callee==="require") {
        const spec=literal(call.arguments[0])
        if (spec) ref(n,scope,"import",spec)
        bind(name(n.name),spec,"*")
        if (ts.isObjectBindingPattern(n.name)) for(const part of n.name.elements)
          bind(name(part.name),spec,name(part.propertyName||part.name))
      }
      if (express.has(callee) || (ts.isPropertyAccessExpression(call.expression)
          && express.has(name(call.expression.expression)) && name(call.expression.name)==="Router"))
        routers.add(name(n.name))
    }
    const variable = ts.isVariableDeclaration(n)
    const fn = variable ? n.initializer : n
    const type = ts.isClassDeclaration(n) ? "class" : ts.isMethodDeclaration(n) ? "method"
      : ts.isInterfaceDeclaration(n) ? "interface" : ts.isTypeAliasDeclaration(n) ? "type"
      : fn && (ts.isFunctionDeclaration(fn)||ts.isArrowFunction(fn)||ts.isFunctionExpression(fn)) ? "function" : ""
    let label=name(n.name)
    if (ts.isParameter(n) || (variable && !type && scope!==id) || (label==="fetch" && (variable || type))) shadow.add(label)
    if (type && label) {
      const key=scope+"#"+label
      if (nodes.has(key) || key.length>950) {
        if (out.issues.length<300) out.issues.push({path,line:location(n).line,message:"Repeated or overlong symbol"})
        return
      }
      const decl=variable ? n.parent.parent : n
      const exported=has(decl,ts.SyntaxKind.DefaultKeyword)?"default":has(decl,ts.SyntaxKind.ExportKeyword)?label:null
      const kind = type==="function" && /^[A-Z]/.test(label) && /[JT]SX/.test(language) ? "component" : type
      nodes.set(key,{...location(n),id:key,module:id,language,label,kind,exported,
        ...(type==="method"?{owner:scope}:{}),
        ...(fn.parameters?{signature:"("+fn.parameters.slice(0,16).map(p=>name(p.name)||"…").join(", ")+")"}:{})})
      scope=key
    }
    if (ts.isCallExpression(n) || ts.isJsxOpeningElement(n) || ts.isJsxSelfClosingElement(n)) {
      const expr=n.expression || n.tagName
      const member=ts.isPropertyAccessExpression(expr)
      const local=member?name(expr.expression):name(expr)
      const prop=member?name(expr.name):""
      const args=n.arguments||[], url=literal(args[0])
      if ((local==="fetch" && !member && !bindings.has(local)) || axios.has(local) && /^(get|post|put|patch|delete|head)$/.test(prop)) {
        let method=prop.toUpperCase() || "GET"
        if (!member && args[1]) {
          const opt=args[1]
          method=null
          if (ts.isObjectLiteralExpression(opt) && opt.properties.every(p=>ts.isPropertyAssignment(p) && !ts.isComputedPropertyName(p.name))) {
            const keys=opt.properties.filter(p=>p.name.text==="method")
            method=keys.length===0?"GET":keys.length===1?literal(keys[0].initializer)?.toUpperCase():null
          }
        }
        ref(n,scope,"request",method && /^[A-Z]{1,10}$/.test(method) && url && /^\/(?!\/)/.test(url)?method+" "+url.split(/[?#]/)[0]:"dynamic or external endpoint")
      } else if (routers.has(local) && /^(get|post|put|patch|delete)$/.test(prop) && url?.startsWith("/")) {
        const route=prop.toUpperCase()+" "+url, key=id+"::"+route
        if (!nodes.has(key)) nodes.set(key,{...location(n),language,module:id,id:key,label:route,kind:"api",route:url,method:prop.toUpperCase()})
        if (name(args.at(-1))) ref(n,key,"handles",name(args.at(-1)))
      } else if (local && local!=="require" && (!member || bindings.has(local))) {
        ref(n,scope,"calls",local+(prop?"."+prop:""))
      }
    }
    ts.forEachChild(n,c=>walk(c,scope,depth+1))
  }
  walk(file,id,0)
  for (const n of nodes.values()) {
    if (n.kind==="component" && !jsxOwners.has(n.id)) n.kind="function"
    if (n.id===id+"#"+n.label && aliases.get(n.label)) n.exported=aliases.get(n.label)
  }
  out.nodes.push(...nodes.values())
  for(const r of refs) {
    if (r.kind==="request" && shadow.has("fetch")) r.target="shadowed request"
    if (r.kind==="calls" || r.kind==="handles") {
      const [key,attr]=r.target.split(".")
      if (shadow.has(key)) r.ambiguous=true
      else if (bindings.has(key)) {
        const [spec,symbol]=bindings.get(key)
        r.spec=spec
        r.symbol=attr ? (symbol==="*"?attr:null) : symbol
      }
    }
    out.refs.push(r)
  }
}
for (const [path,text,language] of input) {
  if (out.nodes.length>=2200) {out.limited=true; break}
  try {parse(path,text,language)}
  catch {out.issues.push({path,line:1,message:"Parser complexity or nesting limit"})}
}
process.stdout.write(JSON.stringify(out))
