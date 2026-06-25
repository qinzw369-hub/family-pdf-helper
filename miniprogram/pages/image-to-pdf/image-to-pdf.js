const { IMAGE_MERGE_URL, IMAGE_SINGLE_UPLOAD_URL, getFriendlyErrorMessage, uploadImagesToPdf } = require('../../utils/api')

const MAX_IMAGE_COUNT = 8

function compressImageIfPossible(filePath) {
  return new Promise((resolve) => {
    if (!filePath || !wx.compressImage) {
      resolve(filePath)
      return
    }

    wx.compressImage({
      src: filePath,
      quality: 50,
      success: (res) => {
        resolve(res.tempFilePath || filePath)
      },
      fail: () => {
        resolve(filePath)
      }
    })
  })
}

Page({
  data: {
    images: [],
    loading: false,
    status: ''
  },

  onLoad() {
    wx.setNavigationBarTitle({ title: '图片转 PDF' })
  },

  chooseImages() {
    if (this.data.loading) return
    const remaining = MAX_IMAGE_COUNT - this.data.images.length
    if (remaining <= 0) {
      wx.showToast({ title: '一次最多支持 8 张图片。', icon: 'none' })
      return
    }

    const onSuccess = async (items) => {
      wx.showLoading({ title: '正在压缩图片' })

      try {
        const selected = []
        for (const item of items) {
          const rawPath = item.tempFilePath || item.path
          const path = await compressImageIfPossible(rawPath)
          selected.push({ path, name: path.split('/').pop() || '图片' })
        }

        const nextImages = this.data.images.concat(selected)
        if (nextImages.length > MAX_IMAGE_COUNT) {
          wx.showToast({ title: '一次最多支持 8 张图片，已自动保留前 8 张。', icon: 'none', duration: 1200 })
        }
        this.setData({ images: nextImages.slice(0, MAX_IMAGE_COUNT), status: '' })
        wx.showToast({ title: `已选择 ${selected.length} 张图片`, icon: 'none', duration: 800 })
      } finally {
        wx.hideLoading()
      }
    }

    if (wx.chooseMedia) {
      wx.chooseMedia({
        count: remaining,
        mediaType: ['image'],
        sizeType: ['compressed'],
        sourceType: ['album', 'camera'],
        success: (res) => onSuccess(res.tempFiles || [])
      })
      return
    }

    wx.chooseImage({
      count: remaining,
      sizeType: ['compressed'],
      sourceType: ['album', 'camera'],
      success: (res) => onSuccess((res.tempFilePaths || []).map((path) => ({ path })))
    })
  },

  removeImage(event) {
    if (this.data.loading) return
    const index = event.currentTarget.dataset.index
    const images = this.data.images.slice()
    images.splice(index, 1)
    this.setData({ images })
    wx.showToast({ title: '已删除', icon: 'none', duration: 500 })
  },

  moveUp(event) {
    if (this.data.loading) return
    const index = event.currentTarget.dataset.index
    if (index <= 0) {
      wx.showToast({ title: '已经是第一张', icon: 'none', duration: 500 })
      return
    }
    const images = this.data.images.slice()
    ;[images[index - 1], images[index]] = [images[index], images[index - 1]]
    this.setData({ images })
    wx.showToast({ title: '已上移', icon: 'none', duration: 500 })
  },

  moveDown(event) {
    if (this.data.loading) return
    const index = event.currentTarget.dataset.index
    if (index >= this.data.images.length - 1) {
      wx.showToast({ title: '已经是最后一张', icon: 'none', duration: 500 })
      return
    }
    const images = this.data.images.slice()
    ;[images[index], images[index + 1]] = [images[index + 1], images[index]]
    this.setData({ images })
    wx.showToast({ title: '已下移', icon: 'none', duration: 500 })
  },

  async generatePdf() {
    if (this.data.loading) return
    if (!this.data.images.length) {
      wx.showToast({ title: '请先选择要转换的文件。', icon: 'none' })
      return
    }
    if (this.data.images.length > MAX_IMAGE_COUNT) {
      wx.showToast({ title: '一次最多支持 8 张图片。', icon: 'none' })
      return
    }

    this.setData({ loading: true, status: '正在上传' })
    console.log('[image-to-pdf] 开始生成', {
      images: this.data.images,
      imagePaths: this.data.images.map((item) => item.path)
    })
    try {
      const result = await uploadImagesToPdf(
        this.data.images.map((item) => item.path),
        (progress) => {
          if (progress.phase === 'uploading') {
            this.setData({ status: `正在上传第 ${progress.current}/${progress.total} 张` })
            return
          }
          this.setData({ status: '正在生成 PDF' })
        }
      )
      this.setData({ status: '生成成功' })
      wx.showToast({ title: 'PDF 生成成功', icon: 'success', duration: 800 })
      wx.navigateTo({
        url: `/pages/result/result?pdfUrl=${encodeURIComponent(result.pdf_url)}&filename=${encodeURIComponent(result.filename)}&fileSize=${result.file_size}&createdAt=${encodeURIComponent(result.created_at)}`
      })
    } catch (error) {
      this.setData({ status: '生成失败' })
      console.error('[image-to-pdf] 生成 PDF 失败', {
        uploadUrl: IMAGE_SINGLE_UPLOAD_URL,
        mergeUrl: IMAGE_MERGE_URL,
        imagePaths: this.data.images.map((item) => item.path),
        error,
        debug: error && error.debug
      })
      wx.showModal({
        title: '生成失败',
        content: getFriendlyErrorMessage(error),
        showCancel: false
      })
    } finally {
      this.setData({ loading: false })
    }
  }
})
