/**
 * 统一请求封装
 * - 自动携带 token
 * - 统一处理响应格式 {code, message, data}
 * - 401 时清除登录态并跳转登录页
 */

const app = getApp();

function request(options) {
  const { url, method = 'GET', data = {}, auth = true } = options;
  const baseUrl = app.globalData.baseUrl;

  return new Promise((resolve, reject) => {
    wx.request({
      url: baseUrl + url,
      method,
      data,
      header: {
        'Content-Type': 'application/json',
        ...(auth && app.globalData.token ? { Authorization: 'Bearer ' + app.globalData.token } : {}),
      },
      success(res) {
        const body = res.data;
        if (body.code === 200) {
          resolve(body.data);
        } else if (body.code === 401) {
          // 登录失效，清除并跳登录
          wx.removeStorageSync('token');
          wx.removeStorageSync('userInfo');
          app.globalData.token = '';
          app.globalData.userInfo = null;
          wx.redirectTo({ url: '/pages/login/index' });
          reject(new Error(body.message));
        } else {
          wx.showToast({ title: body.message || '请求失败', icon: 'none' });
          reject(new Error(body.message));
        }
      },
      fail(err) {
        wx.showToast({ title: '网络错误', icon: 'none' });
        reject(err);
      },
    });
  });
}

module.exports = {
  request,
  get: (url, data) => request({ url, method: 'GET', data }),
  post: (url, data) => request({ url, method: 'POST', data }),
  put: (url, data) => request({ url, method: 'PUT', data }),
  del: (url, data) => request({ url, method: 'DELETE', data }),
};
