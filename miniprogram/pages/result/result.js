const { formatFileSize, previewPdf: openPdf, sharePdf: sendPdf } = require('../../utils/api')

Page({
  data: {
    filename: '',
    pdfUrl: '',
    fileSize: '',
    fileSizeText: '',
    createdAt: '',

    source: '',
    isWordSource: false,

    engine: '',
    engineText: '',
    warning: '',
    hasWarning: false,

    previewLoading: false,
    shareLoading: false,
    saveLoading: false,
    printLoading: false,
    isBusy: false,

    previewButtonText: '预览 PDF',
    shareButtonText: '转发 PDF',
    saveButtonText: '保存 PDF',
    printButtonText: '打印 PDF'
  },

  onLoad(options) {
    wx.setNavigationBarTitle({ title: '转换成功' })

    const filename = decodeURIComponent(options.filename || '文件.pdf')
    const pdfUrl = decodeURIComponent(options.pdfUrl || '')
    const source = decodeURIComponent(options.source || '')
    const engine = decodeURIComponent(options.engine || '')
    const warning = decodeURIComponent(options.warning || '')
    const fileSize = options.fileSize || ''
    const createdAt = decodeURIComponent(options.createdAt || '')

    let engineText = ''
    if (engine === 'onlyoffice') {
      engineText = '高保真转换'
    } else if (engine === 'libreoffice') {
      engineText = '普通转换'
    } else {
      engineText = '未知转换方式'
    }

    this.setData({
      pdfUrl,
      filename: filename.endsWith('.pdf') ? filename : `${filename}.pdf`,
      fileSize,
      fileSizeText: formatFileSize(fileSize),
      createdAt,
      source,
      isWordSource: source === 'word',
      engine,
      engineText,
      warning,
      hasWarning: !!warning
    })
  },

  async previewPdf() {
    if (this.data.isBusy) return

    this.setData({
      isBusy: true,
      previewLoading: true,
      previewButtonText: '正在打开...'
    })

    wx.showLoading({ title: '正在打开 PDF...' })

    try {
      await openPdf(this.data.pdfUrl, this.data.filename)
    } catch (error) {
      wx.showModal({
        title: '预览失败',
        content: error.message || 'PDF 预览失败，请稍后再试。',
        showCancel: false
      })
    } finally {
      wx.hideLoading()
      this.setData({
        isBusy: false,
        previewLoading: false,
        previewButtonText: '预览 PDF'
      })
    }
  },

  async sharePdf() {
    if (this.data.isBusy) return

    this.setData({
      isBusy: true,
      shareLoading: true,
      shareButtonText: '正在准备...'
    })

    wx.showLoading({ title: '正在准备转发...' })

    try {
      await sendPdf(this.data.pdfUrl, this.data.filename)
    } catch (error) {
      wx.showModal({
        title: '转发失败',
        content: error.message || '转发失败，请稍后再试。',
        showCancel: false
      })
    } finally {
      wx.hideLoading()
      this.setData({
        isBusy: false,
        shareLoading: false,
        shareButtonText: '转发 PDF'
      })
    }
  },

  async savePdf() {
    if (this.data.isBusy) return

    wx.showModal({
      title: '保存提示',
      content: '正在打开 PDF，请点击右上角菜单保存或转发。',
      showCancel: false,
      success: async () => {
        this.setData({
          isBusy: true,
          saveLoading: true,
          saveButtonText: '正在打开...'
        })

        wx.showLoading({ title: '正在打开 PDF...' })

        try {
          await openPdf(this.data.pdfUrl, this.data.filename)
        } catch (error) {
          wx.showModal({
            title: '保存失败',
            content: error.message || 'PDF 打开失败，请稍后再试。',
            showCancel: false
          })
        } finally {
          wx.hideLoading()
          this.setData({
            isBusy: false,
            saveLoading: false,
            saveButtonText: '保存 PDF'
          })
        }
      }
    })
  },

  goPrintGuide() {
    if (this.data.isBusy) return

    this.setData({
      isBusy: true,
      printLoading: true,
      printButtonText: '打开中...'
    })

    wx.showToast({
      title: '正在打开打印说明',
      icon: 'none',
      duration: 500
    })

    wx.navigateTo({
      url: `/pages/print-guide/print-guide?pdfUrl=${encodeURIComponent(this.data.pdfUrl)}&filename=${encodeURIComponent(this.data.filename)}`,
      complete: () => {
        this.setData({
          isBusy: false,
          printLoading: false,
          printButtonText: '打印 PDF'
        })
      }
    })
  },

  preview() {
    return this.previewPdf()
  },

  share() {
    return this.sharePdf()
  },

  save() {
    return this.savePdf()
  }
})