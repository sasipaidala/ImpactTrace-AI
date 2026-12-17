import { test, expect } from "@playwright/test"
import { execFileSync } from "node:child_process"

const button = (p,name)=>p.getByRole("button",{name,exact:true})
const uploadFixture = () => execFileSync(process.env.IMPACTTRACE_PYTHON || "python", ["-c", `
import io, sys, zipfile
out = io.BytesIO()
with zipfile.ZipFile(out,"w") as z:
 z.writestr("gateway.py", "from fastapi import FastAPI\\napp = FastAPI()\\n@app.get('/orders')\\ndef orders():\\n    return []")
 z.writestr("client.ts", 'export const load = () => fetch("/orders")')
 z.writestr("Orders.tsx", 'import {load} from "./client"; export function Orders(){ load(); return <main/> }')
 z.writestr("format.js", "export function format(value){return String(value)}")
 z.writestr("View.jsx", "export const View = () => <section/>")
 z.writestr("unparsed.go", "package main")
 z.writestr("Endpoint.java", "class Endpoint { int count(int value) { return value; } }")
 z.writestr("native.c", '#include "native.h"\\nint total(int value) { return value; }')
 z.writestr("native.h", "int total(int value);")
 z.writestr("tool.cpp", "namespace app { struct Tool { int get() { return 1; } }; }")
sys.stdout.buffer.write(out.getvalue())
`])
async function mixed(page) {
  await page.goto("/register")
  await page.getByRole("textbox",{name:"Name",exact:true}).fill("Atlas review")
  await page.getByRole("textbox",{name:"Email",exact:true}).fill("atlas-"+Date.now()+"@example.test")
  await page.getByLabel("Password",{exact:true}).fill("Local test passphrase 42")
  await button(page,"Create account").click()
  await page.getByRole("link",{name:"Connect a repository",exact:true}).click()
  await button(page,"ZIP upload").click()
  await page.getByLabel("Source project ZIP").setInputFiles({name:"order-suite.zip",mimeType:"application/zip",buffer:uploadFixture()})
  await button(page,"Start analysis").click()
  await expect(page.getByRole("progressbar",{name:"Analysis progress"})).toHaveAttribute("value","100",{timeout:20000})
  await button(page,"Open latest snapshot").click()
  await page.getByRole("navigation",{name:"Workspace navigation"}).getByRole("link",{name:"Architecture Intelligence"}).click()
  await expect(page.getByLabel("Analysis coverage")).toContainText("9 / 9 files analyzed")
  await expect(page.getByLabel("Analysis coverage")).toContainText("Go skipped")
}
test("real mixed ZIP, endpoint evidence, minimap and source navigation",async({page})=>{
  await mixed(page)
  await button(page,"Symbols").click()
  await page.getByLabel("Language filter").selectOption("TypeScript")
  await page.getByLabel("Find components").fill("load")
  await expect(page.locator(".evidence-summary strong")).toHaveText("TypeScript:client.ts#load")
  await expect(page.locator(".relation-list")).toContainText(["HTTP · GET /orders"])
  await expect(page.getByRole("img",{name:"Graph overview"})).toBeVisible()
  await page.locator(".evidence-pane").getByRole("link",{name:/client\.ts:/}).first().click()
  await expect(page.locator(".monaco-editor").first()).toBeVisible()
  await expect(page.locator(".view-lines")).toContainText("fetch")
  await expect(page.getByLabel("Syntax language")).toHaveText("typescript")
  await page.getByRole("navigation",{name:"Workspace navigation"}).getByRole("link",{name:"What-if simulator"}).click()
  await page.getByLabel("Source file",{exact:true}).selectOption("client.ts")
  await expect(page.getByRole("textbox",{name:/Proposed TypeScript/})).toBeAttached()
})

test("native language filters, symbol navigation, syntax highlighting and language coverage", async ({page}) => {
  await mixed(page)
  const nav = page.getByRole("navigation",{name:"Workspace navigation"})
  for (const [language, symbol, syntax] of [["Java","count","java"], ["C","total","cpp"], ["C++","get","cpp"]]) {
    await nav.getByRole("link",{name:"Architecture Intelligence"}).click()
    await button(page,"Symbols").click()
    await page.getByLabel("Language filter").selectOption(language)
    await page.getByLabel("Find components").fill(symbol)
    await expect(page.locator(".evidence-summary strong")).toContainText(symbol)
    await page.locator(".evidence-pane").getByRole("link").first().click()
    await expect(page.getByLabel("Syntax language")).toHaveText(syntax)
  }
  await nav.getByRole("link",{name:"Repository Health"}).click()
  await expect(page.getByText(/Language coverage/)).toContainText("C++")
})

test("Gemini proposal is read-only before an explicit What-if handoff", async ({page}) => {
  await page.route("**/api/v1/ai-access", route => route.fulfill({ json: { status: "ready" } }))
  await mixed(page)
  await button(page,"Symbols").click()
  await page.getByLabel("Language filter").selectOption("Java")
  await page.getByLabel("Find components").fill("count")
  await expect(page.locator(".evidence-summary strong")).toContainText("count")
  await page.locator(".evidence-pane").getByRole("link").first().click()
  await page.route("**/api/v1/repository-health/*", async route => {
    if (route.request().method() !== "POST") return route.continue()
    const body = route.request().postDataJSON()
    expect(body).toMatchObject({stage:"review", external:true, topic:"potential bugs"})
    await route.fulfill({json: {
      status:"complete", serving_model:"gemini-fixture", evidence:{path:"Endpoint.java",line:1,end:1},
      review:{status:"hypothesis", explanation:"Test fixture observation.", recommendation:"Review the return value.",
        expected_benefit:"Visible proposal.", side_effects:"Change of behavior.", verification:["Check representative input."]},
      proposed_source:"class Endpoint { int count(int value) { return value + 1; } }",
    }})
  })
  await page.getByLabel("Review goal").selectOption("potential bugs")
  await expect(button(page,"Review component")).toBeDisabled()
  await page.getByRole("checkbox",{name:/Send the selected component/}).check()
  await button(page,"Review component").click()
  await expect(page.getByText("Test fixture observation.")).toBeVisible()
  await expect(page.locator(".monaco-diff-editor .editor.modified .view-lines")).toContainText("value + 1")
  await button(page,"Open proposal in What-if").click()
  await expect(page.getByRole("heading",{name:"What-if simulator"})).toBeVisible()
  expect(page.url()).not.toContain("value")
  await expect(page.locator(".monaco-diff-editor .editor.modified .view-lines")).toContainText("value + 1")
  await button(page,"Analyze proposed change").click()
  await expect(page.getByRole("heading",{name:"Simulate Endpoint.java"}))
    .toBeVisible({timeout:10000})
})
