// pages/login/index.js
const api = require('../../utils/request');
const app = getApp();

Page({
  data: {
    loading: false,
  },

  onWechatLogin() {
    if (this.data.loading) return;
    this.setData({ loading: true });

    // 1. 调微信登录拿 code
    wx.login({
      success: async (res) => {
        if (!res.code) {
          wx.showToast({ title: '微信登录失败', icon: 'none' });
          this.setData({ loading: false });
          return;
        }
        try {
          // 2. 用 code 换后端 token
          const data = await api.post('/auth/wechat-login', { code: res.code }, false);
          app.globalData.token = data.access_token;
          app.globalData.userInfo = data.user;
          wx.setStorageSync('token', data.access_token);
          wx.setStorageSync('userInfo', data.user);
          wx.switchTab({ url: '/pages/index/index' });
        } catch (err) {
          console.error('登录失败', err);
        }
        this.setData({ loading: false });
      },
      fail: () => {
        wx.showToast({ title: '微信授权失败', icon: 'none' });
        this.setData({ loading: false });
      },
    });
  },
});
