# Cinematic Lighting Director

Blender 4.2+ için sahneyi analiz edip kamera ve sahne ölçeğine göre sinematik
ışık rigleri kuran, tamamen kaldırılabilir bir eklenti.

## Özellikler

- World parlaklığı, Sky Texture ve mevcut Sun ışıklarından gündüz/gece algısı
- Seçili nesneleri özne kabul etme veya tüm render geometrisini analiz etme
- Kamera yönüne ve sahne boyutuna göre otomatik yerleşen ışıklar
- 3 gündüz seti: Altın Saat, Bulutlu Drama, Öğle Kontrastı
- 3 gece seti: Ay Işığı, Neon Noir, Sıcak Gece
- Anahtar ışık açısı ve genel yoğunluk kontrolü
- Mevcut ışıkları silmeden isteğe bağlı geçici kapatma
- Tek tuşla rig'i, oluşturulan World kopyasını ve görünüm değişikliklerini kaldırma

## Kurulum

1. Blender'da **Edit > Preferences > Get Extensions** bölümünü açın.
2. Sağ üst menüden **Install from Disk** seçeneğini kullanın.
3. `cinematic_lighting_director-1.0.0.zip` dosyasını seçin.
4. Eklenti etkin değilse yanındaki anahtarı açın.

## Kullanım

1. 3D View içinde `N` tuşuyla yan paneli açın.
2. **Cine Light** sekmesine geçin.
3. İsterseniz özne nesnelerini seçin ve **Sahneyi Analiz Et** düğmesine basın.
4. Gündüz/gece modu ile preset'i seçin.
5. **Sinematik Işıklandırmayı Uygula** düğmesine basın.
6. Her şeyi geri almak için **Sinematik Işıklandırmayı Kaldır** düğmesini kullanın.

Eklentinin ürettiği nesneler `CINE_Lighting_Rig` koleksiyonunda tutulur. Var olan
ışıklar silinmez. “Mevcut Işıkları Geçici Kapat” seçeneği kullanıldıysa önceki
görünürlük durumları kaldırma sırasında geri yüklenir.

## Notlar

- Işık enerjileri analiz edilen sınırların karesiyle ölçeklenir; metre dışı
  ölçekte çalışan sahnelerde **Yoğunluk** ayarıyla ince ayar yapılabilir.
- Otomatik algılama, bağlı ve çok karmaşık World shader ağlarını tam render
  etmez; böyle sahnelerde Gündüz veya Gece modunu elle seçmek daha güvenilirdir.
- Render sonucunu değerlendirirken Rendered View kullanın.
