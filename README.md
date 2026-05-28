# World Football API

Tüm dünya liglerini, kupalarını ve maçlarını kapsayan futbol API'si.

## 🔧 Hızlı Başlangıç (Local)

```bash
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

API: http://localhost:8000
Docs: http://localhost:8000/docs

## ☁️ AWS App Runner'a Deploy (En Kolay)

1. GitHub'a push et
2. AWS Console → App Runner → Create Service
3. Source: GitHub repo
4. Build: Dockerfile
5. Environment variables:
   - `API_KEY`=rastgele-bir-anahtar
   - `DISABLE_BACKGROUND_UPDATES`=true (app runner'da scraping çalıştırma)
6. Deploy → Public URL al

## ☁️ AWS Elastic Beanstalk Deploy

```bash
pip install awsebcli
eb init world-football-api --platform Docker --region us-east-1
eb create world-football-api-prod --envvars API_KEY=your-key,DISABLE_BACKGROUND_UPDATES=true
eb deploy
```

## 📦 Veri Doldurma

Deploy'dan sonra API'in boş. Veriyi doldurmak için:

```bash
# Seçenek 1: TheSportsDB'den (ücretsiz, yasal)
curl -X POST https://your-url/sync-sportsdb

# Seçenek 2: API-Football'dan (lisanslı, $99/ay)
curl -X POST https://your-url/sync-apifootball -H "X-API-Key: your-key"
```

## 🔌 Endpoint'ler

| Metod | Path | Açıklama |
|-------|------|----------|
| GET | /leagues | Ligleri listele |
| GET | /leagues/{id} | Lig detayı |
| GET | /standings/{id} | Puan durumu |
| GET | /teams | Takımlar |
| GET | /teams/{id} | Takım detayı |
| GET | /teams/{id}/form | Form grafiği |
| GET | /matches | Maçlar (filtreleme) |
| GET | /matches/upcoming | Yaklaşan maçlar |
| GET | /matches/live | Canlı maçlar |
| GET | /top-scorers/{id} | Gol krallığı |
| GET | /head-to-head/{t1}/{t2} | İki takım |
| GET | /search?q= | Arama |
| POST | /sync-sportsdb | TheSportsDB doldur |
| POST | /sync-apifootball | API-Football doldur |
| POST | /refresh | Scraper'dan doldur |

## 🚀 RapidAPI Yayınlama

1. https://rapidapi.com/organizations → New Provider
2. API Name: `World Football API`
3. Upload `openapi.json` spec
4. Plans → Free tier 100 req/day ekle
5. Endpoint: AWS'den aldığın URL'yi gir
6. Publish!
