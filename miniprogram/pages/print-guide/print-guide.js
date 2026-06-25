const { previewPdf, sharePdf } = require('../../utils/api')

Page({
  data: {
    pdfUrl: '',
    filename: '',
    previewLoading: false,
    shareLoading: false
  },

  onLoad(options) {
    wx.setNavigationBarTitle({ title: '如何打印 PDF' })
    this.setData({
      pdfUrl: decodeURIComponent(options.pdfUrl || ''),
      filename: decodeURIComponent(options.filename || '文件.pdf')
    })
  },

  async preview() {
    if (this.data.previewLoading || this.data.shareLoading) return
    this.setData({ previewLoading: true })
    wx.showLoading({ title: '正在打开 PDF...' })
    try {
      await previewPdf(this.data.pdfUrl, this.data.filename)
    } catch (error) {
      wx.showModal({ title: '预览失败', content: error.message || 'PDF 预览失败，请稍后再试。', showCancel: false })
    } finally {
      wx.hideLoading()
      this.setData({ previewLoading: false })
    }
  },

  async share() {
    if (this.data.previewLoading || this.data.shareLoading) return
    this.setData({ shareLoading: true })
    wx.showLoading({ title: '正在准备转发...' })
    try {
      await sharePdf(this.data.pdfUrl, this.data.filename)
    } catch (error) {
      wx.showModal({ title: '转发失败', content: error.message || '转发失败，请稍后再试。', showCancel: false })
    } finally {
      wx.hideLoading()
      this.setData({ shareLoading: false })
    }
  },

  backHome() {
    wx.showToast({ title: '正在返回首页', icon: 'none', duration: 500 })
    wx.reLaunch({ url: '/pages/index/index' })
  }
})
