/**
 * Excel export service.
 * Generates a multi-sheet .xlsx workbook per hospital per month using ExcelJS.
 */

import ExcelJS from 'exceljs'
import { saveAs } from 'file-saver'
import { SHEET_COLUMNS } from './classifier.js'

/** All possible sheet names in display order */
const SHEET_ORDER = [
  'VALENCIA',
  'Paquetería',
  'CTA-SAN JUAN ORDINARIOS',
  'NACIONAL',
  'Provincial',
  'C.S.PUBLICA',
  'Almacén',
  'Farmacia',
]

const MONTH_NAMES = [
  'Enero', 'Febrero', 'Marzo', 'Abril', 'Mayo', 'Junio',
  'Julio', 'Agosto', 'Septiembre', 'Octubre', 'Noviembre', 'Diciembre',
]

/**
 * Format a date value for display in the spreadsheet.
 * @param {string|Date} fecha
 * @returns {string}
 */
function formatFecha(fecha) {
  if (!fecha) return ''
  const d = new Date(fecha)
  if (isNaN(d.getTime())) return String(fecha)
  return d.toLocaleDateString('es-ES', { day: '2-digit', month: '2-digit', year: 'numeric' })
}

/**
 * Build the data row array for a given albaran and sheet.
 * VALENCIA and Almacen sheets include tipo_envio as last column.
 */
function buildRow(albaran, hoja) {
  const base = [
    formatFecha(albaran.fecha),
    albaran.remitente || '',
    albaran.destinatario || '',
    albaran.mercancia || '',
  ]

  if (hoja === 'VALENCIA' || hoja === 'Almacén') {
    base.push(albaran.tipo_envio || '')
  }

  return base
}

/**
 * Apply header styling: bold, centered, border.
 */
function styleHeaderRow(row) {
  row.eachCell((cell) => {
    cell.font = { bold: true }
    cell.alignment = { horizontal: 'center', vertical: 'middle' }
    cell.border = {
      top: { style: 'thin' },
      left: { style: 'thin' },
      bottom: { style: 'thin' },
      right: { style: 'thin' },
    }
  })
}

/**
 * Generate and download an Excel workbook for the given albaranes.
 * Only sheets that have data will be created.
 *
 * @param {Array} albaranes - Array of albaran objects (must have `hoja` field)
 * @param {string} hospital - Hospital name (e.g. "Alicante")
 * @param {number} year - Year for the report
 * @param {number} month - Month (1-12) for the report
 */
export async function generateExcel(albaranes, hospital, year, month) {
  const workbook = new ExcelJS.Workbook()
  workbook.creator = 'FactuScan'

  // Group albaranes by hoja
  const grouped = {}
  for (const albaran of albaranes) {
    const hoja = albaran.hoja || 'sin clasificar'
    if (!grouped[hoja]) grouped[hoja] = []
    grouped[hoja].push(albaran)
  }

  const monthName = MONTH_NAMES[(month - 1)] || ''

  // Create sheets in order, only if they have data
  for (const sheetName of SHEET_ORDER) {
    const data = grouped[sheetName]
    if (!data || data.length === 0) continue

    // Sort by fecha ascending (beginning to end of month)
    data.sort((a, b) => new Date(a.fecha) - new Date(b.fecha))

    const columns = SHEET_COLUMNS[sheetName]
    if (!columns) continue

    const sheet = workbook.addWorksheet(sheetName)

    // Row 1: empty
    sheet.addRow([])

    // Row 2: company name centered
    const titleRow = sheet.addRow(['KHAVAEVA REYES S.L.U.'])
    sheet.mergeCells(2, 1, 2, columns.length)
    titleRow.getCell(1).alignment = { horizontal: 'center' }
    titleRow.getCell(1).font = { bold: true, size: 14 }

    // Row 3: subtitle
    const subtitleRow = sheet.addRow(['MENSAJERÍA HOSPITALARIA'])
    sheet.mergeCells(3, 1, 3, columns.length)
    subtitleRow.getCell(1).alignment = { horizontal: 'center' }
    subtitleRow.getCell(1).font = { bold: true, size: 12 }

    // Row 4: month/year
    const dateRow = sheet.addRow([`${monthName} ${year}`])
    sheet.mergeCells(4, 1, 4, columns.length)
    dateRow.getCell(1).alignment = { horizontal: 'center' }
    dateRow.getCell(1).font = { bold: true, size: 11 }

    // Rows 5-6: empty
    sheet.addRow([])
    sheet.addRow([])

    // Row 7: column headers with auto-filter
    const headerRow = sheet.addRow(columns)
    styleHeaderRow(headerRow)
    sheet.autoFilter = {
      from: { row: 7, column: 1 },
      to: { row: 7, column: columns.length },
    }

    // Data from row 8 onward
    for (const albaran of data) {
      const row = sheet.addRow(buildRow(albaran, sheetName))
      row.eachCell((cell) => {
        cell.border = {
          top: { style: 'thin' },
          left: { style: 'thin' },
          bottom: { style: 'thin' },
          right: { style: 'thin' },
        }
      })
    }

    // Auto-width columns
    sheet.columns.forEach((col, i) => {
      let maxLen = columns[i].length
      data.forEach((albaran) => {
        const row = buildRow(albaran, sheetName)
        const val = row[i] || ''
        if (val.length > maxLen) maxLen = val.length
      })
      col.width = Math.min(maxLen + 4, 50)
    })
  }

  // Also handle "sin clasificar" if present
  if (grouped['sin clasificar'] && grouped['sin clasificar'].length > 0) {
    const data = grouped['sin clasificar']
    const columns = ['Fecha', 'Remitente', 'Destinatario', 'Mercancía']
    const sheet = workbook.addWorksheet('Sin clasificar')

    sheet.addRow([])
    const titleRow = sheet.addRow(['KHAVAEVA REYES S.L.U.'])
    sheet.mergeCells(2, 1, 2, columns.length)
    titleRow.getCell(1).alignment = { horizontal: 'center' }
    titleRow.getCell(1).font = { bold: true, size: 14 }

    const subtitleRow = sheet.addRow(['MENSAJERÍA HOSPITALARIA'])
    sheet.mergeCells(3, 1, 3, columns.length)
    subtitleRow.getCell(1).alignment = { horizontal: 'center' }
    subtitleRow.getCell(1).font = { bold: true, size: 12 }

    const dateRow = sheet.addRow([`${monthName} ${year}`])
    sheet.mergeCells(4, 1, 4, columns.length)
    dateRow.getCell(1).alignment = { horizontal: 'center' }
    dateRow.getCell(1).font = { bold: true, size: 11 }

    sheet.addRow([])
    sheet.addRow([])

    const headerRow = sheet.addRow(columns)
    styleHeaderRow(headerRow)

    for (const albaran of data) {
      sheet.addRow([
        formatFecha(albaran.fecha),
        albaran.remitente || '',
        albaran.destinatario || '',
        albaran.mercancia || '',
      ])
    }
  }

  // Generate and download
  const buffer = await workbook.xlsx.writeBuffer()
  const blob = new Blob([buffer], {
    type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
  })
  const filename = `${hospital}_${monthName}_${year}.xlsx`
  saveAs(blob, filename)
}

export default generateExcel
