// BASE_URL 切换说明：
// 1. 微信开发者工具模拟器：使用 http://127.0.0.1:8000
// 2. 手机真机调试：127.0.0.1 指向手机本机，请改成电脑局域网 IP，例如 http://192.168.x.x:8000
// 3. 正式上线：必须改成 HTTPS 域名，并在微信公众平台配置 request/uploadFile/downloadFile 合法域名。

// 当前用于手机真机调试：你的 Mac 局域网 IP
const BASE_URL = 'https://2049.chat'
const IMAGE_UPLOAD_URL = `${BASE_URL}/convert/images`
const IMAGE_SINGLE_UPLOAD_URL = `${BASE_URL}/upload/image`
const IMAGE_MERGE_URL = `${BASE_URL}/convert/uploaded-images`
const DOCX_START_URL = `${BASE_URL}/convert/docx/start`


function getFriendlyErrorMessage(error) {
  const raw =
    (error && error.message) ||
    (error && error.errMsg) ||
    ''

  if (
    raw.includes('TLS') ||
    raw.includes('SSL') ||
    raw.includes('ERR_CONNECTION_RESET') ||
    raw.includes('socket disconnected') ||
    raw.includes('secure TLS connection')
  ) {
    return '网络连接异常，请稍后重试。若持续失败，请检查网络或等待正式域名生效。'
  }

  if (raw.includes('url not in domain list')) {
    return '服务器域名未配置完成，请联系开发者检查小程序合法域名。'
  }

  if (raw.includes('timeout')) {
    return '上传超时，请换个网络或上传更小的文件后重试。'
  }

  if (raw.includes('10MB')) {
    return '单张图片不能超过 10MB。'
  }

  if (raw.includes('30MB')) {
    return 'Word 文件不能超过 30MB。'
  }

  if (raw.includes('8 张') || raw.includes('8张')) {
    return '一次最多支持 8 张图片。'
  }

  return raw || '生成失败，请稍后再试。'
}

function buildFileUrl(pdfUrl) {
  if (!pdfUrl) return ''
  if (pdfUrl.startsWith('http://') || pdfUrl.startsWith('https://')) {
    return pdfUrl
  }
  return `${BASE_URL}${pdfUrl.startsWith('/') ? '' : '/'}${pdfUrl}`
}

function withDebug(error, debug) {
  error.debug = debug
  return error
}

function parseResponseData(rawData) {
  if (typeof rawData !== 'string') {
    return rawData
  }
  return JSON.parse(rawData)
}

function getBackendMessage(result, fallback) {
  try {
    const data = parseResponseData(result.data)
    return (data && (data.detail || data.message)) || fallback
  } catch (error) {
    console.error('[family-pdf-helper] backend error response parse failed', {
      response: result,
      error
    })
    return fallback
  }
}

function parseUploadResult(result, uploadUrl) {
  let data = result.data
  if (typeof data === 'string') {
    try {
      data = parseResponseData(data)
    } catch (error) {
      console.error('[family-pdf-helper] JSON parse error', {
        url: uploadUrl,
        rawResponse: result.data,
        error
      })
      throw withDebug(new Error('生成失败，请稍后再试。'), {
        url: uploadUrl,
        rawResponse: result.data,
        parseError: error
      })
    }
  }
  if (!data.success) {
    console.error('[family-pdf-helper] backend returned non-success', {
      url: uploadUrl,
      response: result
    })
    throw withDebug(new Error(data.detail || data.message || '生成失败，请稍后再试。'), {
      url: uploadUrl,
      rawResponse: result.data,
      parsedResponse: data
    })
  }
  return data
}

function friendlyNetworkError(error, uploadUrl) {
  console.error('[family-pdf-helper] wx network API fail', {
    url: uploadUrl,
    error
  })

  const message =
    (error && error.errMsg) ||
    (error && error.message) ||
    '生成失败，请稍后再试。'

  return withDebug(new Error(message), {
    url: uploadUrl,
    uploadFail: error
  })
}

function uploadOneImage(filePath, index, total) {
  return new Promise((resolve, reject) => {
    wx.uploadFile({
      url: IMAGE_SINGLE_UPLOAD_URL,
      filePath,
      name: 'file',
      success: (res) => {
        try {
          const data = parseUploadResult(res, IMAGE_SINGLE_UPLOAD_URL)
          if (!data.file_id) {
            console.error('[family-pdf-helper] upload image missing file_id', {
              index,
              total,
              url: IMAGE_SINGLE_UPLOAD_URL,
              filePath,
              response: res
            })
            reject(withDebug(new Error('生成失败，请稍后再试。'), {
              index,
              total,
              url: IMAGE_SINGLE_UPLOAD_URL,
              filePath,
              rawResponse: res.data
            }))
            return
          }
          resolve(data.file_id)
        } catch (error) {
          console.error('[family-pdf-helper] upload image response error', {
            index,
            total,
            url: IMAGE_SINGLE_UPLOAD_URL,
            filePath,
            rawResponse: res.data,
            error
          })
          reject(error)
        }
      },
      fail: (error) => {
        console.error('[family-pdf-helper] upload image failed', {
          index,
          total,
          url: IMAGE_SINGLE_UPLOAD_URL,
          filePath,
          error
        })
        reject(friendlyNetworkError(error, IMAGE_SINGLE_UPLOAD_URL))
      }
    })
  })
}

function mergeUploadedImages(fileIds) {
  return new Promise((resolve, reject) => {
    wx.request({
      url: IMAGE_MERGE_URL,
      method: 'POST',
      data: { file_ids: fileIds },
      header: {
        'content-type': 'application/json'
      },
      success: (res) => {
        if (res.statusCode < 200 || res.statusCode >= 300) {
          const message = getBackendMessage(res, '生成失败，请稍后再试。')
          console.error('[family-pdf-helper] merge images HTTP error', {
            url: IMAGE_MERGE_URL,
            file_ids: fileIds,
            response: res
          })
          reject(withDebug(new Error(message), {
            url: IMAGE_MERGE_URL,
            file_ids: fileIds,
            response: res
          }))
          return
        }
        try {
          resolve(parseUploadResult(res, IMAGE_MERGE_URL))
        } catch (error) {
          console.error('[family-pdf-helper] merge images response error', {
            url: IMAGE_MERGE_URL,
            file_ids: fileIds,
            response: res,
            error
          })
          reject(error)
        }
      },
      fail: (error) => {
        console.error('[family-pdf-helper] merge images request fail', {
          url: IMAGE_MERGE_URL,
          file_ids: fileIds,
          error
        })
        reject(friendlyNetworkError(error, IMAGE_MERGE_URL))
      }
    })
  })
}

async function uploadImagesToPdf(imagePaths, onProgress) {
  if (!imagePaths || imagePaths.length === 0) {
    throw new Error('请先选择要转换的文件。')
  }

  const fileIds = []
  for (let index = 0; index < imagePaths.length; index += 1) {
    if (onProgress) {
      onProgress({ phase: 'uploading', current: index + 1, total: imagePaths.length })
    }
    const fileId = await uploadOneImage(imagePaths[index], index + 1, imagePaths.length)
    fileIds.push(fileId)
  }

  if (onProgress) {
    onProgress({ phase: 'merging', current: imagePaths.length, total: imagePaths.length })
  }
  return mergeUploadedImages(fileIds)
}

function uploadDocxToPdf(filePath, fileName) {
  return new Promise((resolve, reject) => {
    if (!filePath) {
      reject(new Error('请先选择要转换的文件。'))
      return
    }

    wx.uploadFile({
      url: `${BASE_URL}/convert/docx`,
      filePath,
      name: 'file',
      formData: { filename: fileName || 'document.docx' },
      success: (res) => {
        try {
          resolve(parseUploadResult(res, `${BASE_URL}/convert/docx`))
        } catch (error) {
          reject(error)
        }
      },
      fail: (error) => reject(friendlyNetworkError(error, `${BASE_URL}/convert/docx`))
    })
  })
}

function startDocxConversion(filePath, fileName) {
  return new Promise((resolve, reject) => {
    if (!filePath) {
      reject(new Error('请先选择要转换的文件。'))
      return
    }

    wx.uploadFile({
      url: DOCX_START_URL,
      filePath,
      name: 'file',
      formData: { filename: fileName || 'document.docx' },
      success: (res) => {
        try {
          resolve(parseUploadResult(res, DOCX_START_URL))
        } catch (error) {
          reject(error)
        }
      },
      fail: (error) => reject(friendlyNetworkError(error, DOCX_START_URL))
    })
  })
}

function getConversionJob(jobId) {
  const jobUrl = `${BASE_URL}/convert/jobs/${jobId}`
  return new Promise((resolve, reject) => {
    wx.request({
      url: jobUrl,
      method: 'GET',
      success: (res) => {
        if (res.statusCode < 200 || res.statusCode >= 300) {
          const message = getBackendMessage(res, '查询转换进度失败，请稍后再试。')
          console.error('[family-pdf-helper] get conversion job HTTP error', {
            url: jobUrl,
            response: res
          })
          reject(withDebug(new Error(message), {
            url: jobUrl,
            response: res
          }))
          return
        }
        try {
          resolve(parseUploadResult(res, jobUrl))
        } catch (error) {
          reject(error)
        }
      },
      fail: (error) => reject(friendlyNetworkError(error, jobUrl))
    })
  })
}

function downloadPdf(pdfUrl) {
  return new Promise((resolve, reject) => {
    const downloadUrl = buildFileUrl(pdfUrl)
    wx.downloadFile({
      url: downloadUrl,
      success: (res) => {
        if (res.statusCode >= 200 && res.statusCode < 300) {
          resolve(res.tempFilePath)
        } else {
          console.error('[family-pdf-helper] wx.downloadFile HTTP error', {
            url: downloadUrl,
            response: res
          })
          reject(withDebug(new Error('PDF 下载失败，请稍后再试。'), {
            url: downloadUrl,
            response: res
          }))
        }
      },
      fail: (error) => {
        console.error('[family-pdf-helper] wx.downloadFile fail', {
          url: downloadUrl,
          error
        })
        reject(friendlyNetworkError(error, downloadUrl))
      }
    })
  })
}

async function previewPdf(pdfUrl) {
  const filePath = await downloadPdf(pdfUrl)
  return new Promise((resolve, reject) => {
    wx.openDocument({
      filePath,
      fileType: 'pdf',
      showMenu: true,
      success: resolve,
      fail: (error) => {
        console.error('[family-pdf-helper] wx.openDocument fail', {
          pdfUrl,
          filePath,
          error
        })
        reject(withDebug(new Error('PDF 预览失败，请稍后再试。'), {
          pdfUrl,
          filePath,
          openDocumentFail: error
        }))
      }
    })
  })
}

async function sharePdf(pdfUrl, filename) {
  const filePath = await downloadPdf(pdfUrl)
  return new Promise((resolve, reject) => {
    wx.shareFileMessage({
      filePath,
      fileName: filename && filename.endsWith('.pdf') ? filename : `${filename || '文件'}.pdf`,
      success: resolve,
      fail: (error) => {
        console.error('[family-pdf-helper] wx.shareFileMessage fail', {
          pdfUrl,
          filePath,
          filename,
          error
        })
        reject(withDebug(new Error('转发失败，请稍后再试。'), {
          pdfUrl,
          filePath,
          filename,
          shareFileMessageFail: error
        }))
      }
    })
  })
}

function formatFileSize(size) {
  const bytes = Number(size || 0)
  if (bytes >= 1024 * 1024) {
    return `${(bytes / 1024 / 1024).toFixed(2)} MB`
  }
  return `${Math.max(bytes / 1024, 1).toFixed(1)} KB`
}

module.exports = {
  getFriendlyErrorMessage,
  BASE_URL,
  IMAGE_UPLOAD_URL,
  IMAGE_MERGE_URL,
  IMAGE_SINGLE_UPLOAD_URL,
  buildFileUrl,
  downloadPdf,
  formatFileSize,
  getConversionJob,
  previewPdf,
  sharePdf,
  startDocxConversion,
  uploadDocxToPdf,
  uploadImagesToPdf
}
