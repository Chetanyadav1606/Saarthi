/** Opens a fetched file in a new tab. The tab must open during the click, or it is blocked as a pop-up. */
export async function openInTab(fetchBlob) {
  const tab = window.open('', '_blank')
  try {
    const url = URL.createObjectURL(await fetchBlob())
    if (tab) tab.location = url
    else window.location.assign(url)
    setTimeout(() => URL.revokeObjectURL(url), 60000)
  } catch (e) {
    tab?.close()
    throw e
  }
}

export async function download(fetchBlob, filename) {
  const url = URL.createObjectURL(await fetchBlob())
  const a = document.createElement('a')
  a.href = url
  a.download = filename || 'document'
  a.click()
  setTimeout(() => URL.revokeObjectURL(url), 60000)
}
