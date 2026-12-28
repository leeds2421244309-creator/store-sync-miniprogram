// app.js
App({
  onLaunch: function () {
    // 从本地缓存恢复登录态
    const token = wx.getStorageSync('token');
    const userInfo = wx.getStorageSync('userInfo');
    if (token) {
      this.globalData.token = token;
      this.globalData.userInfo = userInfo;
    }
  },
  globalData: {
    // 后端地址（开发环境指向本地 FastAPI）
    baseUrl: 'http://127.0.0.1:8000',
    token: '',
    userInfo: null,
  },
});
