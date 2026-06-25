const { BASE_URL, IMAGE_SINGLE_UPLOAD_URL } = require('../../utils/api')

function formatHealthError(error) {
  const lines = [`当前 BASE_URL：${BASE_URL}`]
  if (error && error.errMsg) {
    lines.push(`errMsg：${error.errMsg}`)
  }
  if (error && error.errno !== undefined) {
    lines.push(`errno：${error.errno}`)
  }
  if (error && error.errorCode !== undefined) {
    lines.push(`errorCode：${error.errorCode}`)
  }
  return lines.join('\n')
}

Page({
  data: {
    healthLoading: false,
    uploadTestLoading: false
  },

  onLoad() {
    wx.setNavigationBarTitle({ title: '亲友 PDF 助手' })
  },

  goImageToPdf() {
    wx.showToast({ title: '打开图片转 PDF', icon: 'none', duration: 500 })
    wx.navigateTo({ url: '/pages/image-to-pdf/image-to-pdf' })
  },

  goWordToPdf() {
    wx.showToast({ title: '打开 Word 转 PDF', icon: 'none', duration: 500 })
    wx.navigateTo({ url: '/pages/word-to-pdf/word-to-pdf' })
  },

  goPrivacy() {
    wx.navigateTo({ url: '/pages/privacy/privacy' })
  },

  testBackendConnection() {
    if (this.data.healthLoading || this.data.uploadTestLoading) return
    const url = `${BASE_URL}/health`
    this.setData({ healthLoading: true })
    wx.request({
      url,
      method: 'GET',
      success: (res) => {
        console.log('[family-pdf-helper] health check success', {
          url,
          response: res
        })
        if (res.statusCode >= 200 && res.statusCode < 300 && res.data && res.data.success) {
          wx.showModal({
            title: '后端连接成功',
            content: `当前地址：${BASE_URL}`,
            showCancel: false
          })
          return
        }
        wx.showModal({
          title: '后端连接失败，请检查 BASE_URL、真机调试、合法域名设置',
          content: `当前 BASE_URL：${BASE_URL}\nstatusCode：${res.statusCode}\ndata：${typeof res.data === 'string' ? res.data : JSON.stringify(res.data)}`,
          showCancel: false
        })
      },
      fail: (error) => {
        console.error('[family-pdf-helper] health check fail', {
          url,
          error
        })
        wx.showModal({
          title: '后端连接失败，请检查 BASE_URL、真机调试、合法域名设置',
          content: formatHealthError(error),
          showCancel: false
        })
      },
      complete: () => {
        this.setData({ healthLoading: false })
      }
    })
  },

  testImageUpload() {
    if (this.data.healthLoading || this.data.uploadTestLoading) return
    const handleSelectedImage = (filePath) => {
      const uploadUrl = IMAGE_SINGLE_UPLOAD_URL
      console.log('[family-pdf-helper] test image upload before uploadFile', {
        BASE_URL,
        uploadUrl,
        filePath
      })

      wx.uploadFile({
        url: uploadUrl,
        filePath,
        name: 'file',
        success: (res) => {
          console.log('[family-pdf-helper] test image upload success', res)
          wx.showModal({
            title: '图片上传成功',
            content: `statusCode: ${res.statusCode}\ndata: ${typeof res.data === 'string' ? res.data : JSON.stringify(res.data)}`,
            showCancel: false
          })
        },
        fail: (error) => {
          console.error('[family-pdf-helper] test image upload fail', error)
          wx.showModal({
            title: '图片上传失败',
            content: error && error.errMsg ? error.errMsg : '未知错误',
            showCancel: false
          })
        },
        complete: () => {
          this.setData({ uploadTestLoading: false })
        }
      })
    }

    if (wx.chooseMedia) {
      wx.chooseMedia({
        count: 1,
        mediaType: ['image'],
        sizeType: ['original', 'compressed'],
        sourceType: ['album', 'camera'],
        success: (res) => {
          const file = res.tempFiles && res.tempFiles[0]
          const filePath = file && (file.tempFilePath || file.path)
          if (filePath) {
            this.setData({ uploadTestLoading: true })
            handleSelectedImage(filePath)
          }
        },
        fail: (error) => {
          console.error('[family-pdf-helper] test image chooseMedia fail', error)
        }
      })
      return
    }

    wx.chooseImage({
      count: 1,
      sizeType: ['original', 'compressed'],
      sourceType: ['album', 'camera'],
      success: (res) => {
        const filePath = res.tempFilePaths && res.tempFilePaths[0]
        if (filePath) {
          this.setData({ uploadTestLoading: true })
          handleSelectedImage(filePath)
        }
      },
      fail: (error) => {
        console.error('[family-pdf-helper] test image chooseImage fail', error)
      }
    })
  }
})
