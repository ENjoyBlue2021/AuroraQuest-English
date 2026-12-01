-- Aurora Quest: Otaku no Seiza in Another World
-- Live CD-DA Cutscene Subtitle Overlay for Mesen 2

local SHOW_HUD = false -- set true to show top-left track/time debug line
local SUB_TIMING_OFFSET = 0.0 -- positive shifts subtitles earlier (s), negative shifts later

-- Exact disc track LBA ranges (matching Mesen 2 CdReader)
local TRACKS = {
  { num = 1, first = 0, last = 3365, mode = "AUDIO" },
  { num = 2, first = 3590, last = 26774, mode = "MODE1/2352" },
  { num = 3, first = 26925, last = 37146, mode = "AUDIO" },
  { num = 4, first = 37147, last = 47449, mode = "AUDIO" },
  { num = 5, first = 47450, last = 58107, mode = "AUDIO" },
  { num = 6, first = 58108, last = 68852, mode = "AUDIO" },
  { num = 7, first = 68853, last = 79462, mode = "AUDIO" },
  { num = 8, first = 79463, last = 90961, mode = "AUDIO" },
  { num = 9, first = 90962, last = 97895, mode = "AUDIO" },
  { num = 10, first = 97896, last = 102002, mode = "AUDIO" },
  { num = 11, first = 102003, last = 109583, mode = "AUDIO" },
  { num = 12, first = 109584, last = 118735, mode = "AUDIO" },
  { num = 13, first = 118736, last = 126453, mode = "AUDIO" },
  { num = 14, first = 126454, last = 131179, mode = "AUDIO" },
  { num = 15, first = 131180, last = 149768, mode = "AUDIO" },
  { num = 16, first = 149769, last = 155643, mode = "AUDIO" },
  { num = 17, first = 155644, last = 161384, mode = "AUDIO" },
  { num = 18, first = 161385, last = 182628, mode = "AUDIO" },
  { num = 19, first = 182629, last = 194963, mode = "AUDIO" },
  { num = 20, first = 195188, last = 218223, mode = "MODE1/2352" },
}

-- Subtitles keyed by CD track number
local SUBS = {
  [1] = { -- CD Warning: Standard PC Engine HE System CD-ROM² data track warning
    { s = 0.10, e = 3.96, spk = "Female Announcer", text = "This is an HE System CD-ROM disc.", tl = "\"HE System\" (Home Entertainment System) was Hudson Soft and NEC's official branding for the PC Engine hardware." },
    { s = 4.00, e = 10.00, spk = "Female Announcer", text = "Because track 2 contains computer data, please do not play it.", tl = "" },
    { s = 15.50, e = 19.50, spk = "Female Announcer", text = "This is an HE System CD-ROM disc.", tl = "" },
    { s = 20.00, e = 26.00, spk = "Female Announcer", text = "Because track 2 contains computer data, please do not play it.", tl = "" },
    { s = 31.50, e = 35.50, spk = "Female Announcer", text = "Track 2 will begin shortly. Please stop playback.", tl = "" },
  },
  [9] = { -- Voiced Cutscene: Narrator prologue: The Floating City, female dominance, and the protagonist (\"Otaku-chan\")
    { s = 0.10, e = 5.10, spk = "Narrator", text = "The devastated surface, and the Floating City hovering above it.", tl = "" },
    { s = 5.50, e = 10.00, spk = "Narrator", text = "These two contrasting ways of life were", tl = "" },
    { s = 10.50, e = 18.50, spk = "Narrator", text = "born from yet another - and humanity's final - World War in history.", tl = "" },
    { s = 20.50, e = 27.50, spk = "Narrator", text = "Life on the new land known as the Floating City liberated people from all manner of toil and danger, yet", tl = "" },
    { s = 28.50, e = 35.00, spk = "Narrator", text = "a life without stimulation gradually faded away men's reason for being.", tl = "" },
    { s = 36.50, e = 42.00, spk = "Narrator", text = "The immense power of the Aurora Five Maidens, who appeared out of nowhere,", tl = "" },
    { s = 42.50, e = 48.50, spk = "Narrator", text = "received overwhelming support from women, and female dominance grew ever mightier.", tl = "" },
    { s = 50.00, e = 55.00, spk = "Narrator", text = "At such a time, one man stood up. That man is you.", tl = "" },
    { s = 55.50, e = 61.50, spk = "Narrator", text = "It is said that you were found collapsed in front of a building called the Teleportation Center.", tl = "\"Densou Center\" (電送センター) literally means \"Electrical Transmission Center\", a classic retro sci-fi/RPG term for a teleporter facility." },
    { s = 62.00, e = 69.50, spk = "Narrator", text = "Aside from your own name and the fact that you lived on the surface, everything else had been lost from your memory.", tl = "" },
    { s = 70.50, e = 76.50, spk = "Narrator", text = "Though you ended up becoming famous in the Floating City Jupiter as \"The Collapsed Otaku-chan\",", tl = "\"Yukidaore\" (行き倒れ) refers to someone who collapses on the roadside. Pairing it with the cutesy \"Otaku-chan\" gives it a comedic, self-deprecating 90s otaku vibe." },
    { s = 77.00, e = 81.50, spk = "Narrator", text = "you stood up to reclaim the dignity of men.", tl = "" },
    { s = 82.50, e = 88.00, spk = "Narrator", text = "To make the Aurora Five Maidens recognize that you are a real man!", tl = "" },
  },
  [10] = { -- Voiced Cutscene: Narrator lore intro: Goddess Maya, the twin dragons, and the Aurora Five Maidens
    { s = 0.10, e = 7.26, spk = "Narrator", text = "It is said that in another dimension, in a different space from the world we live in, there is a temple where Maya, the Goddess of Light, resides.", tl = "" },
    { s = 8.90, e = 16.05, spk = "Narrator", text = "Furthermore, a pair of dragons said to always appear whenever the Goddess is in peril dwell in another time-space,", tl = "" },
    { s = 16.50, e = 24.56, spk = "Narrator", text = "and at the Goddess's temple, five guardians - the Guard of Aurora, commonly known as the \"Aurora Five Maidens\" - serve at their post.", tl = "\"Aurora Gonin Musume\" (オーロラ5人娘) uses a classic 80s/90s idol-group / sentai naming style, literally \"The Five Aurora Girls/Maidens\"." },
    { s = 25.45, e = 33.06, spk = "Narrator", text = "Acting on behalf of the Goddess's will, the Aurora Five Maidens fight against the darkness so that the world may be guided by light.", tl = "" },
    { s = 33.50, e = 36.19, spk = "Narrator", text = "They, too, are members of the divine.", tl = "" },
    { s = 37.08, e = 42.45, spk = "Narrator", text = "Are they truly the same people as the Aurora Five Maidens who appeared in the Floating City?", tl = "" },
    { s = 42.90, e = 47.82, spk = "Narrator", text = "If they are the real thing, what is the meaning behind their inexplicable actions?", tl = "" },
    { s = 48.27, e = 51.40, spk = "Narrator", text = "You are the only one who can uncover the truth!", tl = "" },
  },
  [11] = { -- Voiced Cutscene: Aurora Five Maidens explain Indra's revival, the \"Arrow of Indra,\" and the hero Yuima
    { s = 4.00, e = 10.00, spk = "Female 1", text = "It's thanks to you that the five of us were able to awaken. Thank you.", tl = "" },
    { s = 10.50, e = 14.50, spk = "Female 1", text = "It looks like the people of the Floating City have finally come to their senses, too.", tl = "" },
    { s = 15.00, e = 21.00, spk = "Female 1", text = "You've grown plenty strong as well, so you can descend to the surface without fearing the Four Heavenly Kings.", tl = "\"Shitennou\" (四天王, Four Heavenly Kings) is a staple JRPG/anime trope for a villain's four elite generals, originally derived from Buddhist cosmology." },
    { s = 23.00, e = 33.00, spk = "Female 2", text = "What we feared was that the minions of the Dark God would find you before your power could fully manifest.", tl = "" },
    { s = 35.00, e = 42.00, spk = "Female 3", text = "The Dark God Indra is steadily recovering his strength - right inside the Goddess-sama's temple.", tl = "" },
    { s = 43.00, e = 53.00, spk = "Female 3", text = "Once Indra fully restores his power, it will only be a matter of time before he unleashes a psychic energy wave called the \"Arrow of Indra.\"", tl = "A nod to Hindu/Buddhist mythology, where Indra wields the Vajra (thunderbolt) and divine arrows - also a popular motif in 80s/90s manga/anime." },
    { s = 55.00, e = 61.00, spk = "Female 4", text = "The Arrow of Indra possesses the power to destroy dimensions.", tl = "" },
    { s = 62.00, e = 75.00, spk = "Female 4", text = "If that happens, all space-time and dimensions will revert to their primordial state, and the world of darkness sought by Indra and his minions - who are unaffected by it - will be created.", tl = "" },
    { s = 77.00, e = 83.50, spk = "Female 5", text = "The only one who can prevent that is you, who inherited the heart of the Dragon God and gained his power.", tl = "" },
    { s = 84.50, e = 97.00, spk = "Female 5", text = "The Hero Yuima, spoken of in myths now forgotten by the people, truly exists. And the fact that you carry his blood has already been proven.", tl = "" },
  },
  [12] = { -- Voiced Cutscene: Aurora Five Maidens grant the Aurora Pendant; protagonist removes his sunglasses
    { s = 4.00, e = 13.42, spk = "Female 1", text = "The fact that we have acknowledged you is proof enough that you carry the blood of the Hero.", tl = "" },
    { s = 16.89, e = 24.82, spk = "Female 2", text = "If it's you, you can wield the seven Sacred Swords, stand against Indra, and achieve victory!", tl = "" },
    { s = 28.29, e = 38.21, spk = "Female 3", text = "Yuima could not destroy Indra, because he did not act of his own free will. However...", tl = "" },
    { s = 41.68, e = 51.59, spk = "Female 4", text = "You are different. You, who stood up of your own free will, can erase Indra for all eternity.", tl = "" },
    { s = 55.56, e = 62.99, spk = "Female 5", text = "Now is the time to journey to the surface in search of the remaining scattered swords.", tl = "" },
    { s = 63.98, e = 74.89, spk = "Female 2", text = "This was your destiny. Still, it's the path you chose for yourself. Hold your head high and be proud, okay?", tl = "" },
    { s = 75.88, e = 83.32, spk = "Narrator", text = "The Aurora Pendant's glow intensifies. You feel your spirit surging upward.", tl = "" },
    { s = 84.80, e = 91.74, spk = "Narrator", text = "Slowly, you take off your sunglasses - as if casting off something that had been weighing down upon you.", tl = "" },
    { s = 93.73, e = 105.62, spk = "Narrator", text = "The feelings of the Aurora Five Maidens converge into the pendant. Kindness, beauty, knowledge, strength, perseverance... Those feelings granted you a new power.", tl = "" },
    { s = 109.09, e = 120.00, spk = "Female 4", text = "Though our strength may be humble, we shall lend you our aid. Now, to the surface - set forth in search of the Sacred Swords!", tl = "" },
  },
  [13] = { -- Voiced Cutscene: Indra attacks; allies and the Aurora Five Maidens lend their power to the Sacred Sword
    { s = 0.10, e = 13.69, spk = "Indra", text = "Even with the aid of those little wenches, for a mere human to gain such power is impressive. However, I cannot let anyone who stands in my way live.", tl = "" },
    { s = 24.75, e = 35.43, spk = "Male 1", text = "The Sacred Sword is calling! If my power can be of use, I... right now, I can die for you!", tl = "" },
    { s = 37.86, e = 46.11, spk = "Female 1", text = "I'll believe in my own power and give it a shot! I don't care what happens to me!", tl = "" },
    { s = 48.54, e = 59.22, spk = "Female 2", text = "This is the Dragon God's consciousness... If my power can help, I entrust it to you!", tl = "" },
    { s = 60.19, e = 67.47, spk = "Female 3", text = "The Sacred Sword's radiance is returning... Dragon God-sama, grant me strength!", tl = "" },
    { s = 69.90, e = 78.15, spk = "Female 4", text = "To surpass Indra's psychic waves, let us combine our power with yours, Dragon God-sama!", tl = "" },
    { s = 80.58, e = 89.32, spk = "Female 5", text = "I feel a powerful consciousness. Dragon God-sama, your power is becoming one...!", tl = "" },
    { s = 91.26, e = 100.00, spk = "Female 6", text = "Now, everyone's feelings are becoming one. The power of the Dragon God is reviving right here!", tl = "" },
  },
  [14] = { -- Voiced Cutscene: Mysterious voice encouraging the protagonist to rise, followed by Indra laughing
    { s = 0.10, e = 8.10, spk = "Deep Male Voice", text = "Now, rise! Thou art the one who bears the genesis of a new world.", tl = "" },
    { s = 8.50, e = 15.50, spk = "Deep Male Voice", text = "Everyone's consciousness has become one with thee. Have no fear!", tl = "" },
    { s = 16.50, e = 25.50, spk = "Deep Male Voice", text = "Even Indra is resonating with thy consciousness. He holds expectations for thy actions.", tl = "" },
    { s = 26.50, e = 35.50, spk = "Deep Male Voice", text = "Sever the spell of Indra, and of Maya, and create this world! My child!", tl = "" },
    { s = 39.00, e = 49.00, spk = "Indra", text = "Hehehe... Hahahaha! To think there was a human who could survive taking that hit.", tl = "" },
    { s = 50.00, e = 55.50, spk = "Indra", text = "Hehehe... Now that's more like it.", tl = "" },
  },
  [15] = { -- Voiced Cutscene: Final boss Indra's defeat, temple collapse, and Goddess Maya's farewell
    { s = 4.00, e = 11.02, spk = "Indra", text = "You... have obtained power that surpasses my own.", tl = "" },
    { s = 14.10, e = 22.88, spk = "Indra", text = "That's right, Dragon God. By merging with a human, you avoided repeating our mistakes.", tl = "" },
    { s = 24.19, e = 29.90, spk = "Indra", text = "Humans are foolish. However, they hold hidden potential.", tl = "" },
    { s = 31.22, e = 40.44, spk = "Indra", text = "O one born of the gods, who holds hidden potential... Do not repeat the mistakes we made.", tl = "" },
    { s = 42.19, e = 51.41, spk = "Indra", text = "Endure the solitude I have tasted, and the folly of having surpassed the gods.", tl = "" },
    { s = 53.17, e = 60.19, spk = "Indra", text = "We shall vanish from this dimension. We wished to be erased.", tl = "" },
    { s = 61.51, e = 66.34, spk = "Indra", text = "It is no longer... our turn on the stage.", tl = "" },
    { s = 67.65, e = 71.16, spk = "Female", text = "The temple is... disappearing!", tl = "" },
    { s = 88.28, e = 92.67, spk = "Narrator", text = "When you came to, you were standing on the surface.", tl = "" },
    { s = 93.99, e = 96.19, spk = "Narrator", text = "The Sacred Sword lay right before your eyes.", tl = "" },
    { s = 97.50, e = 105.84, spk = "Narrator", text = "It seems the Aurora Five Maidens, Nekketsu, and Jonjon used the last of their strength to teleport you here.", tl = "\"Nekketsu\" (熱血) literally means \"Hot-Blooded\", a classic 80s/90s shonen/otaku archetype name." },
    { s = 108.04, e = 116.38, spk = "Maya", text = "Thank you, Dragon Gods. No - that's not who you are anymore, is it?", tl = "" },
    { s = 118.13, e = 123.84, spk = "Maya", text = "I must also thank your companions.", tl = "" },
    { s = 125.16, e = 133.06, spk = "Maya", text = "There is no need to worry. You will surely meet your wonderful companions again.", tl = "" },
    { s = 137.01, e = 143.60, spk = "Maya", text = "From the moment you defeated Indra, the next trial has begun.", tl = "" },
    { s = 144.47, e = 150.18, spk = "Maya", text = "It is the grand genesis of rebuilding this world.", tl = "" },
    { s = 151.50, e = 155.01, spk = "Maya", text = "I'm glad I met you.", tl = "" },
    { s = 156.33, e = 162.03, spk = "Maya", text = "Because I now know it's alright to leave the future to humanity.", tl = "" },
    { s = 163.79, e = 176.96, spk = "Maya", text = "Humans are full of potential, strong, weak... and above all, our beloved children.", tl = "" },
    { s = 178.71, e = 185.74, spk = "Maya", text = "If you weigh the prosperity of those children against our own existence,", tl = "" },
    { s = 187.05, e = 192.76, spk = "Maya", text = "without even thinking, we ought to choose the path where we fade away.", tl = "" },
    { s = 194.08, e = 197.15, spk = "Maya", text = "Just as we have always done.", tl = "" },
    { s = 198.47, e = 205.49, spk = "Maya", text = "I am fine. It is my destiny to fade away.", tl = "" },
    { s = 206.81, e = 221.30, spk = "Maya", text = "When you create the world with your own hands, I shall appear in that human-made world as a single woman who loves you.", tl = "" },
    { s = 224.81, e = 228.32, spk = "Maya", text = "However, please never forget this one thing:", tl = "" },
    { s = 230.07, e = 237.98, spk = "Maya", text = "Never allow the world to prosper through wicked intentions.", tl = "" },
    { s = 239.73, e = 245.00, spk = "Maya", text = "I understand your feelings. Thank you.", tl = "" },
  },
  [16] = { -- Voiced Cutscene: Ending narration: Sunrise over the new world
    { s = 13.50, e = 19.98, spk = "Narrator", text = "The morning sun was beginning to rise. It was truly the dawn of a new world.", tl = "" },
    { s = 21.37, e = 26.46, spk = "Narrator", text = "The sky grew brighter, dyeing the surroundings in crimson.", tl = "" },
    { s = 27.39, e = 29.70, spk = "Narrator", text = "The roar of the tide was soothing to the ears.", tl = "" },
    { s = 30.63, e = 36.65, spk = "Narrator", text = "What had been lost was far too great, yet it was not as if it could never be reclaimed.", tl = "" },
    { s = 38.04, e = 40.81, spk = "Narrator", text = "The time will surely come when you meet again.", tl = "" },
    { s = 41.74, e = 46.37, spk = "Narrator", text = "Believing so, your heart had regained its calm.", tl = "" },
    { s = 48.22, e = 53.31, spk = "Narrator", text = "A sense of fulfillment from having accomplished your mission filled your heart.", tl = "" },
    { s = 55.17, e = 61.65, spk = "Narrator", text = "A gentle breeze flowing across the quieted surface lightly brushed your cheek as if to comfort you.", tl = "" },
    { s = 63.04, e = 69.06, spk = "Narrator", text = "The warm light of the sun spilling through the gaps in the mountain range enveloped you.", tl = "" },
    { s = 69.98, e = 76.00, spk = "Narrator", text = "As if foretelling your future, filled with hope and light.", tl = "" },
  },
  [17] = { -- Voiced Cutscene: Aurora Five Maidens looking down at Earth from space before descending
    { s = 7.50, e = 14.50, spk = "Female 1", text = "I heard it was devastated, but it doesn't really look that ruined.", tl = "" },
    { s = 15.50, e = 24.50, spk = "Female 2", text = "Looking down from space, that's just how it appears. Once you descend to the surface, you'll realize this beauty is only superficial.", tl = "" },
    { s = 25.00, e = 33.50, spk = "Female 3", text = "I wonder if we'll forget about this pretty planet we're gazing at from space once we go down to the surface...", tl = "" },
    { s = 35.00, e = 47.50, spk = "Female 4", text = "Losing our divinity and memories? Don't worry. Surely, the one who inherited the Dragon God's soul will awaken the powers and memories we're about to lose.", tl = "" },
    { s = 48.00, e = 56.00, spk = "Female 5", text = "And then, as the Guard of Aurora, we shall serve that person. Let us depart soon.", tl = "" },
  },
  [18] = { -- Vocal Song: Japanese anime-style vocal theme song (\"Yozora ni nagareteku...\")
    { s = 38.00, e = 48.50, spk = "Female Vocalist", text = "Even the stars shooting across the night sky cannot grant your wishes", tl = "" },
    { s = 49.50, e = 61.00, spk = "Female Vocalist", text = "On the morning you awaken, gather your courage and set out for the sky", tl = "" },
    { s = 61.50, e = 72.50, spk = "Female Vocalist", text = "Outside the window lies an unknown world - a fantasy is beginning", tl = "" },
    { s = 73.00, e = 87.50, spk = "Female Vocalist", text = "Hold tight to the shining dream in your hands and come find me; I'm waiting for you somewhere in this night", tl = "" },
    { s = 88.00, e = 105.50, spk = "Female Vocalist", text = "If you leap over yesterday and today, you'll surely reach it soon; on a starry night, find me looking up at the sky", tl = "" },
    { s = 110.00, e = 120.50, spk = "Female Vocalist", text = "That mysterious voice is calling out to you from somewhere once again", tl = "" },
    { s = 121.50, e = 133.00, spk = "Female Vocalist", text = "Keep your eyes closed and notice the feelings you can sense right now", tl = "" },
    { s = 133.50, e = 144.50, spk = "Female Vocalist", text = "A wind that knows no sleep whispers a fantasy", tl = "" },
    { s = 145.00, e = 159.50, spk = "Female Vocalist", text = "Hold tight to the shining dream in your hands and come find me; I'm waiting all alone in this universe", tl = "" },
    { s = 160.00, e = 177.50, spk = "Female Vocalist", text = "If you leap over yesterday and today, we'll surely meet again soon; on a starry night, find me as I keep calling out", tl = "" },
    { s = 217.50, e = 231.50, spk = "Female Vocalist", text = "Hold tight to the shining dream in your hands and come find me; I'm waiting for you somewhere in this night", tl = "" },
    { s = 232.00, e = 247.00, spk = "Female Vocalist", text = "Hold tight to the shining dream in your hands and come find me; I'm waiting all alone in this universe", tl = "" },
  },
  [19] = { -- Vocal Song (Non-Game): Spanish acoustic/pop song (\"Yo te quiero navegando en un barquito de papel...\")  -  likely an accidental upload
    { s = 7.50, e = 14.08, spk = "Male Vocalist", text = "I love you sailing in a little paper boat", tl = "" },
    { s = 14.55, e = 20.20, spk = "Male Vocalist", text = "on the sea that the rain gifted you yesterday.", tl = "" },
    { s = 21.14, e = 27.72, spk = "Male Vocalist", text = "I love you imagining being the conductor of a train", tl = "" },
    { s = 28.19, e = 35.25, spk = "Male Vocalist", text = "traveling across the country, from the lamppost to my house.", tl = "" },
    { s = 39.95, e = 46.54, spk = "Male Vocalist", text = "A child's smile matters more to me than death, hate, fear, and more", tl = "" },
    { s = 47.01, e = 53.55, spk = "Male Vocalist", text = "than the lack of life upon your face, because the world lives and will not die.", tl = "" },
    { s = 53.59, e = 60.18, spk = "Male Vocalist", text = "A child's smile matters more to me than death, hate, fear, and more", tl = "" },
    { s = 60.65, e = 67.19, spk = "Male Vocalist", text = "than the lack of life upon your face, because the world lives and will not die.", tl = "" },
    { s = 67.23, e = 73.81, spk = "Male Vocalist", text = "Live! For it is just a single second", tl = "" },
    { s = 74.28, e = 80.40, spk = "Male Vocalist", text = "in the time of the world that they will gift us.", tl = "" },
    { s = 80.87, e = 87.45, spk = "Male Vocalist", text = "And fight! For the moment will come", tl = "" },
    { s = 87.92, e = 94.04, spk = "Male Vocalist", text = "and you will have done nothing for this humanity.", tl = "" },
    { s = 94.51, e = 101.56, spk = "Male Vocalist", text = "Oh, live! For it is just a single second", tl = "" },
    { s = 102.03, e = 108.15, spk = "Male Vocalist", text = "in the time of the world that they will gift us.", tl = "" },
    { s = 108.62, e = 114.73, spk = "Male Vocalist", text = "And fight! For the moment will come", tl = "" },
    { s = 115.20, e = 121.79, spk = "Male Vocalist", text = "and you will have done nothing for this humanity.", tl = "" },
    { s = 138.25, e = 142.48, spk = "Male Vocalist", text = "But don't cry ever again,", tl = "" },
    { s = 142.95, e = 146.71, spk = "Male Vocalist", text = "but don't cry ever again,", tl = "" },
    { s = 147.18, e = 150.95, spk = "Male Vocalist", text = "but don't cry anymore.", tl = "" },
    { s = 152.83, e = 158.00, spk = "Male Vocalist", text = "For this too shall pass.", tl = "" },
  },
}

-- Gameplay TL Notes from translation/tl_notes_runtime.json
local ADDR_TL_STORE = 0xDD57
local ADDR_D1_NEW = 0x738E
local ADDR_TL_NOTE_ID = 0x7471
local GAMEPLAY_TL = {
  [1] = "Pun on 'shirake' (spoiling the mood/killjoy) and 'kemushi' (caterpillar).", -- BTL_0004
  [2] = "Portmanteau of 'Slime' (Dragon Quest's iconic monster) and 'inu' (dog).", -- BTL_0005
  [3] = "Pun on 'namakemono' (sloth/lazybones) and 'wani' (alligator/crocodile).", -- BTL_0008
  [4] = "Parody of the Japanese folktale 'Shitakiri Suzume' (The Tongue-Cut Sparrow), changing 'shitakiri' to 'kitakiri' (came once and never left).", -- BTL_0010
  [5] = "Combines the comical traditional Japanese Hyottoko mask with '1-gou' (#1), a nod to classic tokusatsu/mecha heroes like Kamen Rider #1.", -- BTL_0022
  [6] = "Parody of the famous Edo-period fishmonger folk hero Isshin Tasuke, swapping 'Isshin' for 'nishin' (herring).", -- BTL_0023
  [7] = "Reference to comedian Shimura Ken's famous 'Baka-tonosama' (Idiot Lord) character.", -- BTL_0024
  [8] = "Portmanteau of 'nostalgia' and 'jijii' (old man/geezer).", -- BTL_0032
  [9] = "Parody of Ultraman's iconic battle cry 'Shuwatch!' / 'Shuwah!'.", -- BTL_0033
  [10] = "Parody of the classic 1963 cyborg anime/manga hero '8 Man' (Eitoman) combined with 'himan' (obesity).", -- BTL_0034
  [11] = "Portmanteau of 'kawaii' (cute) and 'inu' (dog).", -- BTL_0040
  [12] = "Parody of Dragon Quest's 'Hagure Metal' (Metal Babble / Liquid Metal Slime) combined with 'inu' (dog).", -- BTL_0042
  [13] = "Parody of Dragon Quest's 'Hoimi Slime' (Healslime) combined with 'inu' (dog).", -- BTL_0044
  [14] = "Parody of 'Gojira' (Godzilla), replacing 'Go-' with 'kochi-' ('this way').", -- BTL_0056
  [15] = "Parody of the kaiju 'Red King' from the Ultraman series.", -- BTL_0058
  [16] = "Direct reference to Masuo Fuguta from the classic anime/manga 'Sazae-san'.", -- BTL_0060
  [17] = "Parody of Ultra Seven (Ultraseven) sporting a mohawk.", -- BTL_0061
  [18] = "Wordplay combining \"monosugoi\" (tremendous) and \"koi\" (carp).", -- BTL_0069
  [19] = "Parody of the 1973 frog anime \"Kerokko Demetan,\" turned into an alien (-seijin).", -- BTL_0081
  [20] = "Pun on \"Daimajin\" (Great Demon God) and \"himajin\" (idle person/slacker).", -- BTL_0084
  [21] = "Pairs with Kochira (\"here\") as \"there,\" parodying Gojira (Godzilla).", -- BTL_0086
  [22] = "Parody of Dragon Quest's Dragon Slime, swapping \"-mu\" for \"-nu\" (from \"inu,\" dog).", -- BTL_0088
  [23] = "Parody of classic yokai like Hitotsume-kozou (One-Eyed Kid) and Mitsume-kozou (Three-Eyed Kid).", -- BTL_0094
  [24] = "Combines \"geba\" (from German \"Gewalt,\" slang for radical student protest) with \"nyudo\" (a bald monk yokai).", -- BTL_0095
  [25] = "A classic Japanese yokai that resembles a crying baby with an old man's face and turns heavy as stone when picked up.", -- BTL_0096
  [26] = "Kaiju-style name derived from \"tako\" (octopus).", -- BTL_0100
  [27] = "Parody of the giant turtle kaiju Gamera.", -- BTL_0101
  [28] = "Parody of Dragon Quest's Healslime (Behoimi Slime).", -- BTL_0102
  [29] = "Combines a traditional comedic \"hyottoko\" mask with \"No. 2\" (2-gou), echoing tokusatsu heroes like Kamen Rider No. 2.", -- BTL_0116
  [30] = "Combines \"baka\" (idiot) with \"-maro,\" an archaic suffix associated with court nobles.", -- BTL_0120
  [31] = "Parody combining Elvis Presley with a samurai.", -- BTL_0121
  [32] = "A small abalone shellfish, also playing on 'bushi' (samurai/warrior).", -- BTL_0122
  [33] = "Portmanteau of 'tako' (octopus) and Mazinger/super robot naming conventions.", -- BTL_0128
  [34] = "Binbogami, a traditional Japanese spirit that brings poverty and misfortune.", -- BTL_0130
  [35] = "Pun combining Beelzebub with 'baby'.", -- BTL_0150
  [36] = "'Serakon' is 90s otaku slang short for 'sailor-fuku complex' (an obsession with schoolgirl sailor uniforms).", -- BTL_0226
  [37] = "\"Bodycon\" (body-conscious) refers to the tight, form-fitting clubwear popular in early-1990s Japan.", -- DLG_0009
  [38] = "Parody of Dekavita C, a popular Japanese vitamin energy drink.", -- DLG_0042
  [39] = "Parody of Regain, a famous Japanese energy drink known for its late-80s/early-90s commercials.", -- DLG_0043
  [40] = "\"Takabii\" is early-90s Japanese slang short for takabisha (haughty/snobby).", -- DLG_0059
  [41] = "Pun on \"nozoki\" (peeping) and \"kii\" (key), forming \"Nozoki-key.\"", -- DLG_0133
  [42] = "'Ikashichau' ('groovy/far out') is dated Showa-era slang, prompting the party's aside.", -- DLG_0254
  [43] = "Parody of Hyuma Hoshi's 'Major League Training Cast' (Dai League Ball Yosei Gips) from the classic baseball manga/anime Kyojin no Hoshi (Star of the Giants).", -- DLG_0271
  [44] = "\"Bodycon\" (body-conscious) refers to the tight-fitting clubwear popular in early-90s Japanese bubble-era discos like Juliana's Tokyo.", -- DLG_0291
  [45] = "\"High-leg\" (hairegu) refers to the high-cut leotards or swimsuits popular in early-90s Japan.", -- DLG_0303
  [46] = "An \"Amanojaku\" is a Japanese yokai known for being contrary; here she jokes that someone who says \"no\" to every question must be an alien from Planet Amanojaku.", -- DLG_0319
  [47] = "Kamaitachi (sickle weasel) is a Japanese yokai that rides whirlwinds and inflicts painless, razor-sharp cuts on passersby.", -- DLG_0339
  [48] = "In Japanese slang, 'springtime' (haru) is associated with weirdos and eccentrics coming out of the woodwork.", -- DLG_0347
  [49] = "Nosebleeds (hanaji) are a classic anime/manga trope indicating intense sexual arousal or excitement.", -- DLG_0354
  [50] = "Kamaitachi ('sickle weasel') is a Japanese yokai said to ride whirlwinds and inflict sharp, painless cuts, traditionally used to explain sudden vacuum-like wind gusts.", -- DLG_0404
  [51] = "Parody of Queen frontman Freddie Mercury; the town itself is named \"Queen.\"", -- DLG_0477
  [52] = "The Freddie 3 Brothers are a parody of Freddie Mercury, frontman of the rock band Queen (matching the nearby town of Queen).", -- DLG_0531
  [53] = "\"Freddie Three Brothers\" (フレディ3兄弟) is a parody of Freddie Mercury, fitting the music and live-house theme of the area.", -- DLG_0577
  [54] = "\"PV\" stands for Promotional Video, the common Japanese music industry term for a music video.", -- DLG_0592
  [55] = "References 'otachidai' (raised dance platforms) made famous by Japanese bubble-era discos like Juliana's Tokyo.", -- DLG_0658
  [56] = "'Apoleon' is a parody of Napoleon cognac/brandy, a famous luxury status liquor in Japan.", -- DLG_0674
  [57] = "Parody of the famous catchphrase 'Itsumo yori ooku mawashite orimasu!' by the traditional Japanese umbrella-spinning acrobat duo Ebi-ichi Somegorou & Somemaru.", -- DLG_0697
  [58] = "The keys (I, Ro, Ha, Ni) follow the traditional Japanese Iroha ordering, equivalent to A, B, C, D.", -- DLG_0923
  [59] = "Murasama Blade is a play on the famed Muramasa swordsmiths.", -- DLG_1074
  [60] = "A parody of Indiana Jones.", -- DLG_1089
  [61] = "References \"Donna Donna,\" the folk song about a calf being led to slaughter.", -- DLG_1109
  [62] = "A play on the Japanese children's magic incantation \"Chichin Pui Pui\" (akin to \"abracadabra\"), replacing \"Pui\" with \"Bui.\"", -- DLG_1116
  [63] = "\"Correction\" (shuusei) is a classic nod to Mobile Suit Zeta Gundam, where officers frequently beat subordinates to \"correct\" their attitude.", -- DLG_1288
  [64] = "Parody of 'Masamune Blade' (swapping 'ma' and 'sa').", -- DLG_1330
  [65] = "'Sakebe' (from sakebu, 'to shout') is a pun on his cousin 'Sukebe-hakase' (sukebe, 'pervert').", -- DLG_1337
  [66] = "Reference to Robert Woodhead, co-creator of the Wizardry RPG series, where Ninjas are feared as ruthless killing machines.", -- DLG_1377
  [67] = "Parody of Napoleon cognac, a classic high-end brandy in Japan.", -- DLG_1427
  [68] = "Fundoshi is a traditional Japanese men's loincloth.", -- DLG_1428
  [69] = "Pun on 'tondemonai' (outrageous) and 'tonde kita' (flew/warped here).", -- DLG_1438
  [70] = "Uses the Japanese slang term 'okama' (effeminate/queer man), reflecting 1990s Japanese pop-culture tropes.", -- DLG_1459
  [71] = "Pun on Napoleon brandy/cognac and Apollo/Apollyon.", -- DLG_1482
  [72] = "Fundoshi is a traditional Japanese loincloth.", -- DLG_1495
  [73] = "'Yamaba' parodies Yamaha Music School, and 'High-EL' parodies Yamaha's Electone (EL) electronic organ.", -- DLG_1504
  [74] = "'Zamasu' and 'zansu' are affected comedic verbal tics, famously associated with Iyami from Osomatsu-kun and upper-class/snobby caricatures.", -- DLG_1507
  [75] = "\"Freddie Three Brothers\" (Furedi 3-kyoudai) is a parody of Queen's Freddie Mercury, fitting the live-house and music theme of the area.", -- DLG_1530
  [76] = "In Japanese, Jonjon mishears 'otenami haiken' ('let's see your skill') as 'otenami haireken', prompting the woman to call her a 'sukapontan' (blockhead).", -- DLG_1614
  [77] = "\"Gachoon!\" is a classic slapstick catchphrase by Japanese comedian Kei Tani (of the Crazy Cats) from the 1960s.", -- DLG_1658
  [78] = "\"Shuusei\" (\"correction\") is a famous Mobile Suit Zeta Gundam reference for beating someone up to straighten them out.", -- DLG_1666
  [79] = "In Japan, the Green Cross (Midori no Juuji) is the standard industrial safety symbol printed on construction hard hats.", -- DLG_1698
  [80] = "Kamaitachi ('sickle weasel') is a Japanese folklore phenomenon where sudden whirlwind vacuums inflict sharp cuts. Nishikigoi are ornamental koi carp.", -- KTB_0088
  [81] = "Kamaitachi is a Japanese folkloric and meteorological term for mysterious razor-like cuts caused by sudden wind vortices and vacuum pockets.", -- KTB_0118
  [82] = "\"Sukebe\" means \"perverted/lecherous\" in Japanese, paired here as a gag name with Sakebe-hakase (\"sakebe\" = \"scream\").", -- KTB_0128
  [83] = "\"Otakky\" (オタッキー) is 90s Japanese slang meaning \"otaku-like\" or \"geeky.\"", -- KTB_0161
  [84] = "'Hinomaru' refers to the Japanese sun-disc flag, acting as a stand-in for Japan, while 'Title Corp.' is a playful pun on real-world manufacturer/game-company naming.", -- KTB_0259
  [85] = "\"Hinomaru\" (lit. \"sun disc\") is the name of the Japanese flag, making the Hinomaru Nation a stand-in for Japan.", -- KTB_0331
  [86] = "Reference to the \"Old Ones\" and the Antarctic geometric ruins from H.P. Lovecraft's Cthulhu Mythos (At the Mountains of Madness).", -- KTB_0397
}


local function findTrack(sector)
  for i = 1, #TRACKS do
    local t = TRACKS[i]
    if sector >= t.first and sector <= t.last then
      return t
    end
  end
  return nil
end

local function formatTime(sec)
  if sec < 0 then sec = 0 end
  local m = math.floor(sec / 60)
  local s = sec - m * 60
  return string.format("%02d:%05.2f", m, s)
end

local function measureTextPx(str)
  if not str or #str == 0 then return 0 end
  local m = emu.measureString(str)
  return (m and m.width) or (#str * 6)
end

-- Word wrapper using Mesen 2's actual variable-width bitmap font metrics
local function wrapLinesPx(str, maxWidthPx)
  local lines = {}
  local cur = ""

  local function pushLongWord(word)
    local chunk = ""
    for i = 1, #word do
      local ch = word:sub(i, i)
      local cand = chunk .. ch
      if #chunk > 0 and measureTextPx(cand) > maxWidthPx then
        table.insert(lines, chunk)
        chunk = ch
      else
        chunk = cand
      end
    end
    return chunk
  end

  for word in str:gmatch("%S+") do
    if #cur == 0 then
      if measureTextPx(word) > maxWidthPx then
        cur = pushLongWord(word)
      else
        cur = word
      end
    else
      local cand = cur .. " " .. word
      if measureTextPx(cand) <= maxWidthPx then
        cur = cand
      else
        table.insert(lines, cur)
        if measureTextPx(word) > maxWidthPx then
          cur = pushLongWord(word)
        else
          cur = word
        end
      end
    end
  end
  if #cur > 0 then
    table.insert(lines, cur)
  end
  return lines
end

local function getVisibleViewport()
  local sz = emu.getDrawSurfaceSize(emu.drawSurface.scriptHud)
  local ox = (sz.overscan and sz.overscan.left) or 0
  local oy = (sz.overscan and sz.overscan.top) or 0
  local oright = (sz.overscan and sz.overscan.right) or 0
  local obottom = (sz.overscan and sz.overscan.bottom) or 0
  local visW = (sz.visibleWidth and sz.visibleWidth > 0) and sz.visibleWidth or (sz.width - ox - oright)
  local visH = (sz.visibleHeight and sz.visibleHeight > 0) and sz.visibleHeight or (sz.height - oy - obottom)
  if visW <= 0 or visH <= 0 then
    local scr = emu.getScreenSize()
    ox = 0
    oy = 0
    visW = ((scr and scr.width) or 256) * 2
    visH = ((scr and scr.height) or 240) * 2
  end
  return ox, oy, visW, visH
end

local function drawCenteredBox(lines, yStart, textColor, bgColor, borderColor, ox, visW)
  local lineH = 10
  local padX = 8
  local padY = 4
  local marginX = 14
  local maxLineW = 0
  local lineWidths = {}
  for i = 1, #lines do
    local lw = measureTextPx(lines[i])
    lineWidths[i] = lw
    if lw > maxLineW then maxLineW = lw end
  end
  local maxBoxW = math.max(40, visW - marginX * 2)
  local boxW = math.min(maxBoxW, maxLineW + padX * 2)
  local boxH = #lines * lineH + padY * 2
  local boxX = ox + math.floor((visW - boxW) / 2)

  emu.drawRectangle(boxX, yStart, boxW, boxH, bgColor, true, 1)
  if borderColor then
    emu.drawRectangle(boxX, yStart, boxW, boxH, borderColor, false, 1)
  end
  for i = 1, #lines do
    local lw = lineWidths[i]
    local tx = math.max(boxX + 4, ox + math.floor((visW - lw) / 2))
    local ty = yStart + padY + (i - 1) * lineH
    emu.drawString(tx, ty, lines[i], textColor, 0xFF000000, 0, 1)
  end
end

local PCE_FRAME_SEC = 1.0 / 59.826098
local curTrk = nil
local curElapsed = -1.0
local isPlaying = false
local syncCooldown = 0
local hudSurfaceInit = false
local startupFrames = 0
local probeSec1 = nil
local activeGameplayTl = nil
local gameplayTlTimer = 0

-- ============================================================================
-- Integrated QoL / Cheat Menu (Toggle with F7/Insert or top-right [F7:QoL] pill)
-- ============================================================================
local qolOpen = false
local qolEncPct = 100
local qolExpMult = 1
local qolEnemy1Hp = false
local qolInfEp = false
local EXP_CHOICES = { 1, 2, 3, 4, 5, 10, 20 }
local ENC_PRESETS = { 0, 30, 50, 100 }
local prevToggleKey = false
local prevMouseLeft = false
local draggingSlider = false
local qolToast = nil
local qolToastTimer = 0

local function readMoneyCT()
  local b0 = emu.read(0x0F77, emu.memType.pceWorkRam) or 0
  local b1 = emu.read(0x0F78, emu.memType.pceWorkRam) or 0
  local b2 = emu.read(0x0F79, emu.memType.pceWorkRam) or 0
  return b0 + b1 * 256 + b2 * 65536
end

local function writeMoneyCT(val)
  if val < 0 then val = 0 end
  if val > 9999999 then val = 9999999 end
  emu.write(0x0F77, val & 0xFF, emu.memType.pceWorkRam)
  emu.write(0x0F78, (val >> 8) & 0xFF, emu.memType.pceWorkRam)
  emu.write(0x0F79, (val >> 16) & 0xFF, emu.memType.pceWorkRam)
  qolToast = string.format("Money set to %d CT", val)
  qolToastTimer = 120
end

local function healParty(includeMp)
  local healed = 0
  for i = 0, 2 do
    local base = 0x1028 + i * 0x40
    local active = emu.read(base + 0x02, emu.memType.pceWorkRam) or 0
    if active ~= 0 then
      local maxEpLo = emu.read(base + 0x21, emu.memType.pceWorkRam) or 0
      local maxEpHi = emu.read(base + 0x22, emu.memType.pceWorkRam) or 0
      local maxEp = maxEpLo + maxEpHi * 256
      if maxEp > 0 and maxEp < 10000 then
        emu.write(base + 0x03, maxEpLo, emu.memType.pceWorkRam)
        emu.write(base + 0x04, maxEpHi, emu.memType.pceWorkRam)
        healed = healed + 1
      end
      if includeMp then
        local maxMpLo = emu.read(base + 0x23, emu.memType.pceWorkRam) or 0
        local maxMpHi = emu.read(base + 0x24, emu.memType.pceWorkRam) or 0
        local maxMp = maxMpLo + maxMpHi * 256
        if maxMp > 0 and maxMp < 10000 then
          emu.write(base + 0x05, maxMpLo, emu.memType.pceWorkRam)
          emu.write(base + 0x06, maxMpHi, emu.memType.pceWorkRam)
        end
      end
    end
  end
  if healed > 0 then
    qolToast = includeMp and string.format("Healed EP & MP (%d members)", healed)
      or string.format("Healed EP (%d members)", healed)
  else
    qolToast = "No active party members found"
  end
  qolToastTimer = 120
end

local function refillPartyEpSilent()
  for i = 0, 2 do
    local base = 0x1028 + i * 0x40
    local active = emu.read(base + 0x02, emu.memType.pceWorkRam) or 0
    if active ~= 0 then
      local maxEpLo = emu.read(base + 0x21, emu.memType.pceWorkRam) or 0
      local maxEpHi = emu.read(base + 0x22, emu.memType.pceWorkRam) or 0
      local maxEp = maxEpLo + maxEpHi * 256
      if maxEp > 0 and maxEp < 10000 then
        emu.write(base + 0x03, maxEpLo, emu.memType.pceWorkRam)
        emu.write(base + 0x04, maxEpHi, emu.memType.pceWorkRam)
      end
    end
  end
end

-- Encounter Rate Hook at $610E: CMP $30ED; BEQ $6126 (CD ED 30 F0 13)
local function onEncounterCheck()
  if qolEncPct >= 100 then return end
  if emu.read(0x610E, emu.memType.pceMemory) ~= 0xCD
     or emu.read(0x610F, emu.memType.pceMemory) ~= 0xED
     or emu.read(0x6110, emu.memType.pceMemory) ~= 0x30
     or emu.read(0x6111, emu.memType.pceMemory) ~= 0xF0
     or emu.read(0x6112, emu.memType.pceMemory) ~= 0x13 then
    return
  end
  local st = emu.getState()
  local curA = (st and st["cpu.a"]) or 0
  local newA = (qolEncPct <= 0) and 0 or math.floor(curA * qolEncPct / 100)
  st["cpu.a"] = newA
  emu.setState(st)
end

-- Battle EXP Multiplier Hook at $87D4 (after STA $9F6A, before LDA $31DA)
local function onBattleExp()
  if qolExpMult <= 1 then return end
  if emu.read(0x87D1, emu.memType.pceMemory) ~= 0x8D
     or emu.read(0x87D2, emu.memType.pceMemory) ~= 0x6A
     or emu.read(0x87D3, emu.memType.pceMemory) ~= 0x9F
     or emu.read(0x87D4, emu.memType.pceMemory) ~= 0xAD
     or emu.read(0x87D5, emu.memType.pceMemory) ~= 0xDA
     or emu.read(0x87D6, emu.memType.pceMemory) ~= 0x31 then
    return
  end
  local e0 = emu.read(0x9F68, emu.memType.pceMemory) or 0
  local e1 = emu.read(0x9F69, emu.memType.pceMemory) or 0
  local e2 = emu.read(0x9F6A, emu.memType.pceMemory) or 0
  local expVal = e0 + e1 * 256 + e2 * 65536
  local scaled = expVal * qolExpMult
  if scaled > 9999999 then scaled = 9999999 end
  emu.write(0x9F68, scaled & 0xFF, emu.memType.pceMemory)
  emu.write(0x9F69, (scaled >> 8) & 0xFF, emu.memType.pceMemory)
  emu.write(0x9F6A, (scaled >> 16) & 0xFF, emu.memType.pceMemory)
end

-- Battle Init Hook at $65DE (Bank 0x0F000 mapped at $6000-$7FFF, right after enemy HP init loop)
local function onBattleInit()
  if not qolEnemy1Hp and not qolInfEp then return end
  if emu.read(0x65DE, emu.memType.pceMemory) ~= 0xA9
     or emu.read(0x65DF, emu.memType.pceMemory) ~= 0xFF
     or emu.read(0x65E0, emu.memType.pceMemory) ~= 0x85
     or emu.read(0x65E1, emu.memType.pceMemory) ~= 0x33
     or emu.read(0x65E2, emu.memType.pceMemory) ~= 0xC2
     or emu.read(0x65E3, emu.memType.pceMemory) ~= 0xB9
     or emu.read(0x65E4, emu.memType.pceMemory) ~= 0xDA
     or emu.read(0x65E5, emu.memType.pceMemory) ~= 0x31 then
    return
  end
  if qolEnemy1Hp then
    for i = 0, 7 do
      local slot = emu.read(0x11DA + i, emu.memType.pceWorkRam) or 0xFF
      if (slot & 0x80) ~= 0 then break end
      if (slot & 0x10) == 0 then
        local off = 0x0864 + i * 0x10
        local hp = (emu.read(off, emu.memType.pceWorkRam) or 0)
                 + (emu.read(off + 1, emu.memType.pceWorkRam) or 0) * 256
        if hp > 1 then
          emu.write(off, 1, emu.memType.pceWorkRam)
          emu.write(off + 1, 0, emu.memType.pceWorkRam)
        end
      end
    end
  end
  if qolInfEp then
    refillPartyEpSilent()
  end
end

-- Battle Load Enemy Hook at $94DF (Bank 0x09000 mapped at $8000-$9FFF, loading $2864,Y/$2865,Y -> $2911,X/$2912,X)
local function onBattleLoadEnemy()
  if not qolEnemy1Hp then return end
  if emu.read(0x94DF, emu.memType.pceMemory) ~= 0xB9
     or emu.read(0x94E0, emu.memType.pceMemory) ~= 0x64
     or emu.read(0x94E1, emu.memType.pceMemory) ~= 0x28
     or emu.read(0x94E2, emu.memType.pceMemory) ~= 0x9D
     or emu.read(0x94E3, emu.memType.pceMemory) ~= 0x11
     or emu.read(0x94E4, emu.memType.pceMemory) ~= 0x29
     or emu.read(0x94E5, emu.memType.pceMemory) ~= 0xB9
     or emu.read(0x94E6, emu.memType.pceMemory) ~= 0x65
     or emu.read(0x94E7, emu.memType.pceMemory) ~= 0x28
     or emu.read(0x94E8, emu.memType.pceMemory) ~= 0x9D
     or emu.read(0x94E9, emu.memType.pceMemory) ~= 0x12
     or emu.read(0x94EA, emu.memType.pceMemory) ~= 0x29 then
    return
  end
  local st = emu.getState()
  local yOff = (st and st["cpu.y"]) or 0xFF
  if yOff <= 0x70 and (yOff & 0x0F) == 0 then
    local off = 0x0864 + yOff
    local hp = (emu.read(off, emu.memType.pceWorkRam) or 0)
             + (emu.read(off + 1, emu.memType.pceWorkRam) or 0) * 256
    if hp > 1 then
      emu.write(off, 1, emu.memType.pceWorkRam)
      emu.write(off + 1, 0, emu.memType.pceWorkRam)
    end
  end
end

-- Battle Party Writeback Hook at $964E (Bank 0x09000 mapped at $8000-$9FFF, before KO check at $9659)
local function onBattlePartyWriteback()
  if not qolInfEp then return end
  if emu.read(0x964E, emu.memType.pceMemory) ~= 0xBD
     or emu.read(0x964F, emu.memType.pceMemory) ~= 0x11
     or emu.read(0x9650, emu.memType.pceMemory) ~= 0x29
     or emu.read(0x9651, emu.memType.pceMemory) ~= 0x91
     or emu.read(0x9652, emu.memType.pceMemory) ~= 0x36
     or emu.read(0x9653, emu.memType.pceMemory) ~= 0xC8
     or emu.read(0x9654, emu.memType.pceMemory) ~= 0xBD
     or emu.read(0x9655, emu.memType.pceMemory) ~= 0x12
     or emu.read(0x9656, emu.memType.pceMemory) ~= 0x29
     or emu.read(0x9657, emu.memType.pceMemory) ~= 0x91
     or emu.read(0x9658, emu.memType.pceMemory) ~= 0x36 then
    return
  end
  local st = emu.getState()
  local xOff = (st and st["cpu.x"]) or 0xFF
  if xOff > 0x40 then return end
  local ptr = (emu.read(0x0036, emu.memType.pceWorkRam) or 0)
            + (emu.read(0x0037, emu.memType.pceWorkRam) or 0) * 256
  if ptr ~= 0x3029 and ptr ~= 0x3069 and ptr ~= 0x30A9 then
    return
  end
  local wramBase = ptr - 0x2000
  local maxEpLo = emu.read(wramBase + 0x20, emu.memType.pceWorkRam) or 0
  local maxEpHi = emu.read(wramBase + 0x21, emu.memType.pceWorkRam) or 0
  local maxEp = maxEpLo + maxEpHi * 256
  if maxEp > 0 and maxEp < 10000 then
    emu.write(0x0911 + xOff, maxEpLo, emu.memType.pceWorkRam)
    emu.write(0x0912 + xOff, maxEpHi, emu.memType.pceWorkRam)
  end
end

local function pointInRect(px, py, rx, ry, rw, rh)
  return px >= rx and px <= (rx + rw) and py >= ry and py <= (ry + rh)
end

local function drawButton(x, y, w, h, label, active, hover)
  local bg = active and 0x202A66CC or (hover and 0x20384466 or 0x20182034)
  local bd = active and 0x0088CCFF or (hover and 0x007799CC or 0x60556688)
  local tc = active and 0x00FFFFFF or 0x00DDDDFF
  emu.drawRectangle(x, y, w, h, bg, true, 1)
  emu.drawRectangle(x, y, w, h, bd, false, 1)
  local tw = measureTextPx(label)
  local tx = x + math.floor((w - tw) / 2)
  local ty = y + math.floor((h - 9) / 2)
  emu.drawString(tx, ty, label, tc, 0xFF000000, 0, 1)
end

local function drawCheckbox(x, y, w, h, label, checked, hover)
  local bg = checked and 0x20183A2A or (hover and 0x20384466 or 0x20182034)
  local bd = checked and 0x0044CC77 or (hover and 0x007799CC or 0x60556688)
  local tc = checked and 0x00FFFFFF or 0x00DDDDFF
  emu.drawRectangle(x, y, w, h, bg, true, 1)
  emu.drawRectangle(x, y, w, h, bd, false, 1)
  local bx, by = x + 3, y + 2
  emu.drawRectangle(bx, by, 10, 10, checked and 0x0044CC77 or 0x20101828, true, 1)
  emu.drawRectangle(bx, by, 10, 10, checked and 0x0088FFAA or 0x808899BB, false, 1)
  if checked then
    emu.drawRectangle(bx + 2, by + 2, 6, 6, 0x00CCFFDD, true, 1)
  end
  local ty = y + math.floor((h - 9) / 2)
  emu.drawString(x + 17, ty, label, tc, 0xFF000000, 0, 1)
end

local function updateAndDrawQol()
  if not hudSurfaceInit then
    emu.selectDrawSurface(emu.drawSurface.scriptHud, 2)
    hudSurfaceInit = true
  end

  local toggleKey = emu.isKeyPressed("F7") or emu.isKeyPressed("Insert")
  if toggleKey and not prevToggleKey then
    qolOpen = not qolOpen
    draggingSlider = false
  end
  prevToggleKey = toggleKey

  if qolToastTimer > 0 then
    qolToastTimer = qolToastTimer - 1
    if qolToastTimer == 0 then qolToast = nil end
  end

  local ox, oy, visW, visH = getVisibleViewport()
  local scr = emu.getScreenSize()
  local scrW = (scr and scr.width and scr.width > 0) and scr.width or 256
  local scrH = (scr and scr.height and scr.height > 0) and scr.height or 240
  local ms = emu.getMouseState() or {}
  local mx = ox + ((ms.x or -999) * visW / scrW)
  local my = oy + ((ms.y or -999) * visH / scrH)
  local mLeft = ms.left == true
  local mClick = mLeft and not prevMouseLeft

  -- Top-right toggle pill
  local pillTags = {}
  if qolEncPct ~= 100 or qolExpMult ~= 1 then
    table.insert(pillTags, string.format("%d%%/%dx", qolEncPct, qolExpMult))
  end
  if qolEnemy1Hp then
    table.insert(pillTags, "1HP")
  end
  if qolInfEp then
    table.insert(pillTags, "InfEP")
  end
  local pillText = "F7:QoL"
  if #pillTags > 0 then
    pillText = "F7:QoL " .. table.concat(pillTags, " ")
  end
  local pillW = measureTextPx(pillText) + 10
  local pillH = 14
  local pillX = ox + visW - pillW - 6
  local pillY = oy + 6
  local pillHover = pointInRect(mx, my, pillX, pillY, pillW, pillH)
  drawButton(pillX, pillY, pillW, pillH, pillText, qolOpen, pillHover)
  if mClick and pillHover then
    qolOpen = not qolOpen
    draggingSlider = false
    mClick = false
  end

  if not qolOpen then
    draggingSlider = false
    prevMouseLeft = mLeft
    return
  end

  -- Modal QoL Panel
  local panW = math.min(340, visW - 24)
  local panH = 208
  local panX = ox + math.floor((visW - panW) / 2)
  local panY = oy + math.floor((visH - panH) / 2)
  emu.drawRectangle(panX, panY, panW, panH, 0x180E1426, true, 1)
  emu.drawRectangle(panX, panY, panW, panH, 0x0066AAFF, false, 1)

  -- Title bar + Close [X]
  emu.drawRectangle(panX, panY, panW, 18, 0x20182A55, true, 1)
  emu.drawString(panX + 8, panY + 4, "Aurora Quest QoL Menu  (F7)", 0x00FFEE88, 0xFF000000, 0, 1)
  local clsX, clsY, clsW, clsH = panX + panW - 20, panY + 2, 16, 14
  local clsHover = pointInRect(mx, my, clsX, clsY, clsW, clsH)
  drawButton(clsX, clsY, clsW, clsH, "X", false, clsHover)
  if mClick and clsHover then
    qolOpen = false
    draggingSlider = false
    prevMouseLeft = mLeft
    return
  end

  local innerX = panX + 10
  local y = panY + 22

  -- Section 1: Encounter Rate Slider (0%..100%)
  emu.drawString(innerX, y, string.format("Encounter Rate: %d%%", qolEncPct), 0x00FFFFFF, 0xFF000000, 0, 1)
  y = y + 12
  local slX, slY, slW, slH = innerX, y, panW - 68, 12
  if mClick and pointInRect(mx, my, slX - 4, slY - 3, slW + 8, slH + 6) then
    draggingSlider = true
  end
  if not mLeft then
    draggingSlider = false
  end
  if draggingSlider then
    local t = (mx - slX) / slW
    if t < 0 then t = 0 elseif t > 1 then t = 1 end
    qolEncPct = math.floor((t * 20) + 0.5) * 5
  end
  emu.drawRectangle(slX, slY + 3, slW, 6, 0x20222A40, true, 1)
  emu.drawRectangle(slX, slY + 3, slW, 6, 0x606688AA, false, 1)
  local fillW = math.floor(slW * qolEncPct / 100)
  if fillW > 0 then
    emu.drawRectangle(slX, slY + 3, fillW, 6, 0x0044AAFF, true, 1)
  end
  local knobX = slX + fillW - 3
  emu.drawRectangle(knobX, slY, 7, slH, 0x00FFEE88, true, 1)

  -- [-] and [+] 5% step buttons next to slider
  local mBtnX = slX + slW + 6
  local pBtnX = mBtnX + 24
  local mHov = pointInRect(mx, my, mBtnX, slY - 1, 20, 14)
  local pHov = pointInRect(mx, my, pBtnX, slY - 1, 20, 14)
  drawButton(mBtnX, slY - 1, 20, 14, "-", false, mHov)
  drawButton(pBtnX, slY - 1, 20, 14, "+", false, pHov)
  if mClick and mHov then qolEncPct = math.max(0, qolEncPct - 5) end
  if mClick and pHov then qolEncPct = math.min(100, qolEncPct + 5) end

  y = y + 16
  local bx = innerX
  for i = 1, #ENC_PRESETS do
    local p = ENC_PRESETS[i]
    local lbl = p .. "%"
    local bw = 42
    local hov = pointInRect(mx, my, bx, y, bw, 14)
    drawButton(bx, y, bw, 14, lbl, qolEncPct == p, hov)
    if mClick and hov then qolEncPct = p end
    bx = bx + bw + 6
  end

  -- Section 2: EXP Multiplier
  y = y + 19
  emu.drawString(innerX, y, string.format("EXP Multiplier: %dx", qolExpMult), 0x00FFFFFF, 0xFF000000, 0, 1)
  y = y + 12
  bx = innerX
  for i = 1, #EXP_CHOICES do
    local mult = EXP_CHOICES[i]
    local lbl = mult .. "x"
    local bw = (mult >= 10) and 38 or 34
    local hov = pointInRect(mx, my, bx, y, bw, 14)
    drawButton(bx, y, bw, 14, lbl, qolExpMult == mult, hov)
    if mClick and hov then qolExpMult = mult end
    bx = bx + bw + 5
  end

  -- Section 3: Money (CT)
  y = y + 19
  local curCT = readMoneyCT()
  emu.drawString(innerX, y, string.format("Money (CT): %d CT", curCT), 0x00FFFFFF, 0xFF000000, 0, 1)
  y = y + 12
  local ctBtns = {
    { lbl = "+1k",   fn = function(c) return c + 1000 end },
    { lbl = "+10k",  fn = function(c) return c + 10000 end },
    { lbl = "+100k", fn = function(c) return c + 100000 end },
    { lbl = "999k",  fn = function(_) return 999999 end },
    { lbl = "Zero",  fn = function(_) return 0 end },
  }
  bx = innerX
  for i = 1, #ctBtns do
    local b = ctBtns[i]
    local bw = 54
    local hov = pointInRect(mx, my, bx, y, bw, 14)
    drawButton(bx, y, bw, 14, b.lbl, false, hov)
    if mClick and hov then
      writeMoneyCT(b.fn(curCT))
    end
    bx = bx + bw + 6
  end

  -- Section 4: Party Heal (EP / MP)
  y = y + 19
  emu.drawString(innerX, y, "Party:", 0x00FFFFFF, 0xFF000000, 0, 1)
  y = y + 12
  local healEpHov = pointInRect(mx, my, innerX, y, 88, 14)
  drawButton(innerX, y, 88, 14, "Heal EP", false, healEpHov)
  if mClick and healEpHov then
    healParty(false)
  end
  local healAllX = innerX + 94
  local healAllHov = pointInRect(mx, my, healAllX, y, 110, 14)
  drawButton(healAllX, y, 110, 14, "Heal EP + MP", false, healAllHov)
  if mClick and healAllHov then
    healParty(true)
  end

  -- Section 5: Battle Cheats
  y = y + 19
  emu.drawString(innerX, y, "Battle Cheats:", 0x00FFFFFF, 0xFF000000, 0, 1)
  y = y + 12
  local e1HpHov = pointInRect(mx, my, innerX, y, 152, 14)
  drawCheckbox(innerX, y, 152, 14, "Enemies 1 HP", qolEnemy1Hp, e1HpHov)
  if mClick and e1HpHov then
    qolEnemy1Hp = not qolEnemy1Hp
    qolToast = "Enemies 1 HP: " .. (qolEnemy1Hp and "ON" or "OFF")
    qolToastTimer = 120
  end
  local infEpX = innerX + 160
  local infEpHov = pointInRect(mx, my, infEpX, y, 152, 14)
  drawCheckbox(infEpX, y, 152, 14, "Permanent EP", qolInfEp, infEpHov)
  if mClick and infEpHov then
    qolInfEp = not qolInfEp
    if qolInfEp then
      refillPartyEpSilent()
    end
    qolToast = "Permanent EP (Battle): " .. (qolInfEp and "ON" or "OFF")
    qolToastTimer = 120
  end

  if qolToast then
    emu.drawString(innerX, panY + panH - 13, qolToast, 0x0088FF88, 0xFF000000, 0, 1)
  end

  prevMouseLeft = mLeft
end

local function onGameplayTlStore()
  -- Verify Bank +$0C (STA $7471) is currently mapped at ADDR_TL_STORE
  if emu.read(ADDR_TL_STORE, emu.memType.pceMemory) ~= 0x8D
     or emu.read(ADDR_TL_STORE + 1, emu.memType.pceMemory) ~= 0x71
     or emu.read(ADDR_TL_STORE + 2, emu.memType.pceMemory) ~= 0x74 then
    return
  end
  local st = emu.getState()
  local nid = st and st["cpu.a"] or 0
  local txt = GAMEPLAY_TL[nid]
  if txt and #txt > 0 then
    activeGameplayTl = txt
    gameplayTlTimer = 480
  end
end

local function onGameplayD1New()
  activeGameplayTl = nil
  gameplayTlTimer = 0
end

local function bcdToInt(b)
  return math.floor(b / 16) * 10 + (b % 16)
end

local function findTrackByNum(num)
  for i = 1, #TRACKS do
    if TRACKS[i].num == num then
      return TRACKS[i]
    end
  end
  return nil
end

-- Hook System Card 3.0 BIOS CD_PLAY ($E012)
local function onCdPlay()
  local bh = emu.read(0x20FB, emu.memType.pceMemory)
  local al = emu.read(0x20F8, emu.memType.pceMemory)
  local ah = emu.read(0x20F9, emu.memType.pceMemory)
  local bl = emu.read(0x20FA, emu.memType.pceMemory)
  local trk = nil

  local mode = bh & 0xC0
  if mode == 0x80 then
    -- Track number mode (BCD in _al)
    trk = findTrackByNum(bcdToInt(al))
  elseif mode == 0x00 then
    -- LBA mode (_al = hi, _ah = mid, _bl = lo)
    local lba = al * 65536 + ah * 256 + bl
    trk = findTrack(lba)
  end

  if trk then
    curTrk = trk
    curElapsed = -1.0 -- wait for CD drive seek delay to finish before displaying
    isPlaying = true
    syncCooldown = 10
    emu.log(string.format("Aurora Subs: CD_PLAY Track %02d (bh=$%02X al=$%02X)", trk.num, bh, al))
  else
    emu.log(string.format("Aurora Subs: CD_PLAY unknown (bh=$%02X al=$%02X ah=$%02X bl=$%02X)", bh, al, ah, bl))
  end
end

-- Hook CD_PAUSE ($E018), CD_READ ($E009), CD_RESET ($E003)
local function onCdStop()
  if isPlaying then
    isPlaying = false
    curTrk = nil
    curElapsed = -1.0
    syncCooldown = 0
  end
end

local function syncFromCdState()
  local st = emu.getState()
  if (st["cdrom.audioPlayer.seekDelay"] or 0) > 0 then
    curElapsed = -1.0
    syncCooldown = 10
    return true
  end

  local curSec = st["cdrom.audioPlayer.currentSector"]
  local curSamp = st["cdrom.audioPlayer.currentSample"] or 0
  local endSec = st["cdrom.audioPlayer.endSector"] or 0
  local trk = curSec and findTrack(curSec) or nil

  if trk and trk.mode == "AUDIO" and (endSec == 0 or curSec <= endSec) then
    curTrk = trk
    curElapsed = (curSec - trk.first + curSamp / 588.0) / 75.0
    syncCooldown = 60
    return true
  elseif endSec > 0 and curSec and curSec > endSec then
    onCdStop()
    return false
  end

  syncCooldown = 60
  return true
end

local function onEndFrame()
  updateAndDrawQol()

  -- Draw active gameplay TL Note banner even when no CD-DA cutscene is playing
  if gameplayTlTimer > 0 then
    if emu.read(0x7FFD, emu.memType.pceMemory) ~= 0 then
      gameplayTlTimer = math.max(gameplayTlTimer, 180)
    else
      gameplayTlTimer = gameplayTlTimer - 1
      if gameplayTlTimer == 0 then
        activeGameplayTl = nil
      end
    end
  end

  if activeGameplayTl and not isPlaying then
    if not hudSurfaceInit then
      emu.selectDrawSurface(emu.drawSurface.scriptHud, 2)
      hudSurfaceInit = true
    end
    local ox, oy, visW, visH = getVisibleViewport()
    local maxTextW = math.max(120, visW - 44)
    local tlWrapped = wrapLinesPx("TL Note: " .. activeGameplayTl, maxTextW)
    local yTop = oy + (SHOW_HUD and 20 or 10)
    drawCenteredBox(tlWrapped, yTop, 0x00FFEE88, 0x35101028, 0x60FFCC44, ox, visW)
  end

  if not isPlaying or not curTrk then
    if startupFrames < 12 then
      startupFrames = startupFrames + 1
      if startupFrames == 2 then
        local st = emu.getState()
        probeSec1 = st["cdrom.audioPlayer.currentSector"]
      elseif startupFrames == 10 and probeSec1 then
        local st = emu.getState()
        local sec2 = st["cdrom.audioPlayer.currentSector"]
        if sec2 and sec2 > probeSec1 then
          local trk = findTrack(sec2)
          if trk and trk.mode == "AUDIO" then
            isPlaying = true
            curTrk = trk
            syncFromCdState()
          end
        end
      end
    end
    return
  end

  syncCooldown = syncCooldown - 1
  if syncCooldown <= 0 then
    if not syncFromCdState() then
      return
    end
  elseif curElapsed >= 0 then
    curElapsed = curElapsed + PCE_FRAME_SEC
  end

  if curElapsed < 0 then
    return
  end

  local trackSubs = SUBS[curTrk.num]
  if not trackSubs and not SHOW_HUD then
    return
  end

  if not hudSurfaceInit then
    emu.selectDrawSurface(emu.drawSurface.scriptHud, 2)
    hudSurfaceInit = true
  end

  local ox, oy, visW, visH = getVisibleViewport()

  if SHOW_HUD then
    local subTag = trackSubs and "[SUBS]" or "[BGM]"
    local hud = string.format("Track %02d %s %s", curTrk.num, subTag, formatTime(curElapsed))
    emu.drawString(ox + 8, oy + 6, hud, 0x0088FF88, 0x40000000, 0, 1)
  end

  if not trackSubs then return end

  local tQuery = curElapsed + SUB_TIMING_OFFSET
  local activeLine = nil
  for i = 1, #trackSubs do
    local ln = trackSubs[i]
    if tQuery >= ln.s and tQuery <= ln.e then
      activeLine = ln
      break
    end
  end

  if activeLine then
    local maxTextW = math.max(120, visW - 44)
    local mainText = activeLine.text
    if activeLine.spk and #activeLine.spk > 0 then
      mainText = "[" .. activeLine.spk .. "] " .. mainText
    end
    local wrapped = wrapLinesPx(mainText, maxTextW)
    local boxH = #wrapped * 10 + 8
    local yBottom = oy + visH - boxH - 10
    drawCenteredBox(wrapped, yBottom, 0x00FFFFFF, 0x35000000, 0x804488FF, ox, visW)

    if activeLine.tl and #activeLine.tl > 0 then
      local tlWrapped = wrapLinesPx("TL Note: " .. activeLine.tl, maxTextW)
      local yTop = oy + (SHOW_HUD and 20 or 10)
      drawCenteredBox(tlWrapped, yTop, 0x00FFEE88, 0x35101028, 0x60FFCC44, ox, visW)
    end
  end
end

emu.addMemoryCallback(onCdPlay, emu.callbackType.exec, 0xE012, 0xE012)
emu.addMemoryCallback(onCdStop, emu.callbackType.exec, 0xE018, 0xE018)
emu.addMemoryCallback(onCdStop, emu.callbackType.exec, 0xE009, 0xE009)
emu.addMemoryCallback(onCdStop, emu.callbackType.exec, 0xE003, 0xE003)
if ADDR_TL_STORE and ADDR_D1_NEW then
  emu.addMemoryCallback(onGameplayTlStore, emu.callbackType.exec, ADDR_TL_STORE, ADDR_TL_STORE)
  emu.addMemoryCallback(onGameplayD1New, emu.callbackType.exec, ADDR_D1_NEW, ADDR_D1_NEW)
end
emu.addMemoryCallback(onEncounterCheck, emu.callbackType.exec, 0x610E, 0x610E)
emu.addMemoryCallback(onBattleExp, emu.callbackType.exec, 0x87D4, 0x87D4)
emu.addMemoryCallback(onBattleInit, emu.callbackType.exec, 0x65DE, 0x65DE)
emu.addMemoryCallback(onBattleLoadEnemy, emu.callbackType.exec, 0x94DF, 0x94DF)
emu.addMemoryCallback(onBattlePartyWriteback, emu.callbackType.exec, 0x964E, 0x964E)
emu.addEventCallback(onEndFrame, emu.eventType.endFrame)
emu.displayMessage("Aurora Subs", "Loaded Subtitles + QoL Menu (F7)!")
