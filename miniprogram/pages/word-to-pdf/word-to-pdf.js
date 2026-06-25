const { formatFileSize, getConversionJob, getFriendlyErrorMessage, startDocxConversion } = require('../../utils/api')

const POLL_INTERVAL_MS = 2000
const MAX_WAIT_MS = 5 * 60 * 1000

function getErrorMessage(error, fallback) {
  if (!error) return fallback
  const debug = error.debug || {}
  const uploadFail = debug.uploadFail || {}
  const parts = []
  if (error.message) parts.push(error.message)
  if (uploadFail.errMsg) parts.push(uploadFail.errMsg)
  if (uploadFail.errno !== undefined) parts.push(`errno: ${uploadFail.errno}`)
  if (uploadFail.errorCode !== undefined) parts.push(`errorCode: ${uploadFail.errorCode}`)
  return parts.length ? parts.join('\n') : fallback
}

Page({
  data: {
    filePath: '',
    fileName: '',
    fileSizeText: '',
    loading: false,
    status: '',
    progress: 0
  },

  pollTimer: null,
  pollStartedAt: 0,

  onLoad() {
    wx.setNavigationBarTitle({ title: 'Word 转 PDF' })
  },

  onUnload() {
    this.clearPollTimer()
  },

  clearPollTimer() {
    if (this.pollTimer) {
      clearTimeout(this.pollTimer)
      this.pollTimer = null
    }
  },

  chooseDocx() {
    if (this.data.loading) return
    this.clearPollTimer()
    wx.chooseMessageFile({
      count: 1,
      type: 'file',
      extension: ['docx'],
      success: (res) => {
        const file = res.tempFiles && res.tempFiles[0]
        if (!file) return
        if (!file.name.toLowerCase().endsWith('.docx')) {
          wx.showToast({ title: '请上传 .docx 格式文件。', icon: 'none' })
          return
        }
        this.setData({
          filePath: file.path,
          fileName: file.name,
          fileSizeText: formatFileSize(file.size),
          status: '已选择 Word 文件',
          progress: 0
        })
        wx.showToast({ title: '已选择 Word 文件', icon: 'none', duration: 800 })
      }
    })
  },

  schedulePoll(jobId) {
    this.clearPollTimer()
    this.pollTimer = setTimeout(() => {
      this.pollJob(jobId)
    }, POLL_INTERVAL_MS)
  },

  async pollJob(jobId) {
    if (!this.data.loading) return
    if (Date.now() - this.pollStartedAt > MAX_WAIT_MS) {
      this.clearPollTimer()
      this.setData({
        loading: false,
        status: '文档较复杂，请稍后重试',
        progress: 100
      })
      wx.showModal({
        title: '转换超时',
        content: '文档较复杂，请稍后重试',
        showCancel: false
      })
      return
    }

    try {
      const job = await getConversionJob(jobId)
      const progress = Number(job.progress || 0)
      if (job.status === 'pending') {
        this.setData({ status: '正在排队，请稍候...', progress })
        this.schedulePoll(jobId)
        return
      }
      if (job.status === 'running') {
        this.setData({ status: '正在转换，请稍候...', progress })
        this.schedulePoll(jobId)
        return
      }
      if (job.status === 'success') {
        this.clearPollTimer()
        const engineText = job.engine === 'onlyoffice' ? '高保真转换完成' : '普通转换完成，复杂排版可能有差异'
        this.setData({ loading: false, status: engineText, progress: 100 })
        wx.showToast({ title: job.engine === 'onlyoffice' ? '高保真转换完成' : 'Word 转 PDF 成功', icon: 'success', duration: 800 })
        if (job.warning) {
          wx.showModal({ title: '转换提示', content: job.warning, showCancel: false })
        }
        wx.navigateTo({
          url: `/pages/result/result?source=word&pdfUrl=${encodeURIComponent(job.pdf_url)}&filename=${encodeURIComponent(job.filename)}&fileSize=${job.file_size}&createdAt=${encodeURIComponent('')}&engine=${encodeURIComponent(job.engine || '')}&warning=${encodeURIComponent(job.warning || '')}`
        })
        return
      }

      this.clearPollTimer()
      this.setData({ loading: false, status: '转换失败', progress })
      wx.showModal({
        title: '转换失败',
        content: job.error || 'Word 转换失败，请检查文件格式或稍后再试',
        showCancel: false
      })
    } catch (error) {
      this.clearPollTimer()
      this.setData({ loading: false, status: '转换失败' })
      wx.showModal({
        title: '转换失败',
        content: getErrorMessage(error, '查询转换进度失败，请稍后再试'),
        showCancel: false
      })
    }
  },

  async convertDocx() {
    if (this.data.loading) return
    if (!this.data.filePath) {
      wx.showToast({ title: '请先选择要转换的文件。', icon: 'none' })
      return
    }

    this.clearPollTimer()
    this.setData({ loading: true, status: '正在上传 Word 文件...', progress: 0 })
    try {
      const result = await startDocxConversion(this.data.filePath, this.data.fileName)
      this.pollStartedAt = Date.now()
      this.setData({ status: '正在转换，请稍候', progress: 5 })
      this.schedulePoll(result.job_id)
    } catch (error) {
      this.setData({ loading: false, status: '转换失败' })
      wx.showModal({
        title: '转换失败',
        content: getErrorMessage(error, 'Word 转换失败，请检查文件格式或稍后再试'),
        showCancel: false
      })
    }
  }
})
