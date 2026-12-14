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
  await expect(page.getByLabel("Analysis coverage")).toContainText("5 / 5 files analyzed")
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
