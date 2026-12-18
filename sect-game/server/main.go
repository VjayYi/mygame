package main

import (
	"crypto/rand"
	"crypto/sha256"
	"database/sql"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"github.com/gin-gonic/gin"
	_ "github.com/lib/pq"
	"log"
	"net/http"
	"net/url"
	"os"
	"strings"
	"time"
	"unicode/utf8"
)

var db *sql.DB

func token() string {
	b := make([]byte, 24)
	if _, e := rand.Read(b); e != nil {
		panic(e)
	}
	return hex.EncodeToString(b)
}
func digest(s string) string { return fmt.Sprintf("%x", sha256.Sum256([]byte(s))) }

type Card struct {
	ID, Name, Grade string
	Power           int
}
type Garden struct {
	Worker                             string
	Seeds, Boosts, Herbs, Batch, Yield int
	Ready                              int64
}
type State struct {
	Garden                            *Garden
	Name                              string
	Students, Gate                    []Card
	Last                              int64
	Tier, Tickets, Stone, Ore, Marrow int
	Buildings                         map[string]int
}
type Action struct{ Op, Value string }

const interval int64 = 15 // local vertical slice, not live balance
func settle(s *State, now int64) {
	if s.Name == "" || now < s.Last {
		return
	}
	if s.Garden == nil {
		s.Garden = &Garden{Seeds: 3, Boosts: 1}
	}
	if g := s.Garden; g.Worker != "" && g.Ready > 0 && now >= g.Ready {
		g.Herbs += g.Yield
		g.Ready = 0
	}
	n := (now - s.Last) / interval
	surnames := strings.Fields("沈 林 顾 谢 宋 许 江 陆 温 徐 叶 柳 苏 闻 裴 秦 程 何 池 唐 方 孟 卫 萧 钟 余 纪 韩 楚 上官")
	given := strings.Fields("青禾 照雪 闻溪 云舟 知微 归山 怀瑾 南枝 行简 观澜 松年 既明 念慈 清越 景初 鹤眠 见秋 澄心 临川 星野 疏桐 望舒 听雨 守拙 长宁 雁回 兰因 云岫 砚 舟 衡 珩 澈 霁 朔 宁 骞 朴 桐 棠")
	used := map[string]bool{}
	for _, group := range [][]Card{s.Students, s.Gate} {
		for _, c := range group {
			used[c.Name] = true
		}
	}
	for i := int64(0); i < n && len(s.Gate) < 4; i++ {
		id := token()
		raw, _ := hex.DecodeString(id)
		total := len(surnames) * len(given)
		start := (int(raw[0])<<8 | int(raw[1])) % total
		for step := 0; step < total; step++ {
			p := (start + step) % total
			name := surnames[p/len(given)] + given[p%len(given)]
			if !used[name] {
				used[name] = true
				s.Gate = append(s.Gate, Card{id, name, "蓝", 180})
				break
			}
		}
	}
	s.Last += n * interval
}
func apply(s *State, a Action, now int64) error {
	switch a.Op {
	case "state":
	case "first":
		if len(s.Students) == 0 {
			s.Students = []Card{{token(), "陆青竹", "紫", 320}}
		}
	case "name":
		v := strings.TrimSpace(a.Value)
		if len(s.Students) == 0 || v == "" || utf8.RuneCountInString(v) > 12 {
			return errors.New("请先收首徒，并填写1～12字宗门名")
		}
		if s.Name == "" {
			s.Name = v
			s.Last = now - interval
		} else if s.Name != v {
			return errors.New("山门已命名")
		}
	case "admit":
		for i, c := range s.Gate {
			if c.ID == a.Value {
				if len(s.Students) >= 8 {
					return errors.New("试玩席位已满")
				}
				s.Students = append(s.Students, c)
				s.Gate = append(s.Gate[:i], s.Gate[i+1:]...)
				return nil
			}
		}
		for _, c := range s.Students {
			if c.ID == a.Value {
				return nil
			}
		}
		return errors.New("未找到来客")
	case "gardenAssign", "gardenSow", "gardenBoost":
		g := s.Garden
		if s.Name == "" || g == nil || s.Buildings["药园"] < 1 {
			return errors.New("请先开山立宗")
		}
		switch a.Op {
		case "gardenAssign":
			for _, c := range s.Students {
				if c.ID == a.Value {
					g.Worker = c.ID
					return nil
				}
			}
			return errors.New("未找到门人")
		case "gardenSow":
			if a.Value != fmt.Sprint(g.Batch+1) || g.Ready != 0 || g.Worker == "" {
				return errors.New("请刷新药园并确认弟子已在岗")
			}
			if g.Seeds > 0 {
				g.Seeds--
			} else if s.Stone >= 2 {
				s.Stone -= 2
			} else {
				return errors.New("灵石不足，无法购买下一袋种子")
			}
			g.Batch++
			lv := s.Buildings["药园"]
			g.Yield = 2 + lv
			g.Ready = now + int64(35-5*lv)
		case "gardenBoost":
			if a.Value != fmt.Sprint(g.Batch) || g.Ready == 0 || g.Boosts < 1 {
				return errors.New("当前作物不可催熟，请刷新药园")
			}
			g.Boosts--
			g.Ready = now
		}
	case "build":
		parts := strings.Split(a.Value, ":")
		if len(parts) != 2 || s.Name == "" {
			return errors.New("建设条件不足")
		}
		lv, ok := s.Buildings[parts[0]]
		if !ok {
			return errors.New("未知建筑")
		}
		if parts[1] == fmt.Sprint(lv) {
			return nil
		}
		if lv >= 3 || parts[1] != fmt.Sprint(lv+1) {
			return errors.New("请刷新建筑等级")
		}
		cost, ore, m := 125, 12, 0
		if lv == 2 {
			cost, ore, m = 156, 14, 2
		}
		if s.Stone < cost || s.Ore < ore || s.Marrow < m {
			return errors.New("材料不足")
		}
		s.Stone -= cost
		s.Ore -= ore
		s.Marrow -= m
		s.Buildings[parts[0]]++
	case "promote":
		if s.Tier == 1 {
			return nil
		}
		p := 320
		for _, c := range s.Students {
			p += c.Power
		}
		if s.Name == "" || p < 800 {
			return errors.New("宗门战力不足800")
		}
		for _, lv := range s.Buildings {
			if lv < 3 {
				return errors.New("山门、弟子舍、药园均需达到3级")
			}
		}
		s.Tier = 1
		s.Tickets += 10
	default:
		return errors.New("未知操作")
	}
	return nil
}
func fail(c *gin.Context, n int, s string) { c.AbortWithStatusJSON(n, gin.H{"error": s}) }
func login(c *gin.Context) {
	var a Action
	if c.ShouldBindJSON(&a) != nil {
		fail(c, 400, "登录参数错误")
		return
	}
	uid := ""
	switch a.Op {
	case "guest":
		if os.Getenv("SECT_LOCAL_DEMO") != "1" {
			fail(c, 403, "试玩登录未启用")
			return
		}
		uid = "guest:" + token()
	case "douyin":
		app, secret := os.Getenv("DY_APP_ID"), os.Getenv("DY_APP_SECRET")
		if app == "" || secret == "" {
			fail(c, 503, "尚未配置抖音登录凭证，可返回选择本机试玩")
			return
		}
		if a.Value == "" {
			fail(c, 400, "缺少抖音登录凭证")
			return
		}
		q := url.Values{"appid": {app}, "secret": {secret}, "code": {a.Value}}
		req, _ := http.NewRequestWithContext(c.Request.Context(), http.MethodGet, "https://minigame.zijieapi.com/mgplatform/api/apps/jscode2session?"+q.Encode(), nil)
		req.Header.Set("Content-Type", "application/json")
		r, e := (&http.Client{Timeout: 6 * time.Second}).Do(req)
		if e != nil {
			fail(c, 502, "抖音登录请求未完成")
			return
		}
		defer r.Body.Close()
		var x struct {
			Openid         string
			Error, Errcode int
		}
		if r.StatusCode != 200 || json.NewDecoder(r.Body).Decode(&x) != nil || x.Error != 0 || x.Errcode != 0 || x.Openid == "" {
			fail(c, 401, "抖音登录未通过")
			return
		}
		uid = "dy:" + app + ":" + x.Openid
	case "wechat":
		app, secret := os.Getenv("WX_APP_ID"), os.Getenv("WX_APP_SECRET")
		if app == "" || secret == "" {
			fail(c, 503, "尚未配置微信服务端登录凭证")
			return
		}
		q := url.Values{"appid": {app}, "secret": {secret}, "js_code": {a.Value}, "grant_type": {"authorization_code"}}
		r, e := (&http.Client{Timeout: 6 * time.Second}).Get("https://api.weixin.qq.com/sns/jscode2session?" + q.Encode())
		if e != nil {
			fail(c, 502, "微信登录请求未完成")
			return
		}
		defer r.Body.Close()
		var x struct {
			Openid  string
			Errcode int
		}
		if json.NewDecoder(r.Body).Decode(&x) != nil || x.Errcode != 0 || x.Openid == "" {
			fail(c, 401, "微信登录未通过")
			return
		}
		uid = "wx:" + x.Openid
	default:
		fail(c, 400, "未知登录方式")
		return
	}
	k := token()
	initial, _ := json.Marshal(State{Buildings: map[string]int{"山门": 1, "弟子舍": 1, "药园": 1}, Stone: 900, Ore: 90, Marrow: 6, Students: []Card{}, Gate: []Card{}})
	tx, e := db.Begin()
	if e != nil {
		fail(c, 503, "数据库不可用")
		return
	}
	defer tx.Rollback()
	_, e = tx.Exec(`insert into sect_players(id,data) values($1,$2) on conflict do nothing`, uid, string(initial))
	if e == nil {
		_, e = tx.Exec(`insert into sect_sessions(k,uid) values($1,$2)`, digest(k), uid)
	}
	if e != nil || tx.Commit() != nil {
		fail(c, 500, "登录未保存")
		return
	}
	c.JSON(200, gin.H{"token": k})
}
func act(c *gin.Context) {
	var a Action
	if c.ShouldBindJSON(&a) != nil {
		fail(c, 400, "无效操作")
		return
	}
	tx, e := db.Begin()
	if e != nil {
		fail(c, 503, "暂不能结算")
		return
	}
	defer tx.Rollback()
	var uid string
	var raw []byte
	e = tx.QueryRow(`select p.id,p.data from sect_players p join sect_sessions s on s.uid=p.id where s.k=$1 and s.created>now()-interval '30 days' for update of p`, digest(c.GetHeader("Authorization"))).Scan(&uid, &raw)
	if e == sql.ErrNoRows {
		fail(c, 401, "请重新登录")
		return
	}
	if e != nil {
		fail(c, 500, "存档读取失败")
		return
	}
	var s State
	if json.Unmarshal(raw, &s) != nil {
		fail(c, 500, "存档格式错误")
		return
	}
	now := time.Now().Unix()
	settle(&s, now)
	if e = apply(&s, a, now); e != nil {
		fail(c, 409, e.Error())
		return
	}
	settle(&s, now)
	raw, _ = json.Marshal(s)
	_, e = tx.Exec(`update sect_players set data=$1 where id=$2`, string(raw), uid)
	if e != nil || tx.Commit() != nil {
		fail(c, 500, "结算未确认，请重试")
		return
	}
	c.JSON(200, s)
}
func main() {
	var e error
	db, e = sql.Open("postgres", os.Getenv("DATABASE_URL"))
	if e != nil {
		log.Fatal("数据库配置无效")
	}
	_, e = db.Exec(`create table if not exists sect_players(id text primary key,data jsonb not null);create table if not exists sect_sessions(k text primary key,uid text not null references sect_players(id),created timestamptz not null default now())`)
	if e != nil {
		log.Fatal("数据库初始化失败")
	}
	gin.SetMode(gin.ReleaseMode)
	r := gin.New()
	r.Use(gin.Recovery())
	r.POST("/api/login", login)
	r.POST("/api/action", act)
	r.GET("/", func(c *gin.Context) { c.File("../preview/index.html") })
	log.Fatal(r.Run("127.0.0.1:18763"))
}
