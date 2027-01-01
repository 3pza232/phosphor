#include "core/audio.hpp"
#include <cmath>

namespace phos {
namespace {
constexpr int kSemitoneA4 = 69;
constexpr float kFreqA4 = 440.0f;

/// 半音相对 A4 的频率
float semitone_freq(int midi_note) {
    return kFreqA4 * std::pow(2.0f, static_cast<float>(midi_note - kSemitoneA4) / 12.0f);
}

int note_name_to_midi(const std::string& note) {
    if (note.size() < 2) return -1;
    static const int kBase[] = {9, 11, 0, 2, 4, 5, 7};  // A B C D E F G
    char letter = note[0];
    int index = -1;
    switch (letter) {
        case 'C': case 'c': index = 2; break;
        case 'D': case 'd': index = 3; break;
        case 'E': case 'e': index = 4; break;
        case 'F': case 'f': index = 5; break;
        case 'G': case 'g': index = 6; break;
        case 'A': case 'a': index = 0; break;
        case 'B': case 'b': index = 1; break;
        default: return -1;
    }
    int semitone = kBase[index];
    size_t pos = 1;
    if (note[pos] == '#') {
        ++semitone;
        ++pos;
    } else if (note[pos] == 'b') {
        --semitone;
        ++pos;
    }
    if (pos >= note.size()) return -1;
    int octave = 0;
    for (; pos < note.size(); ++pos) {
        if (note[pos] < '0' || note[pos] > '9') return -1;
        if (octave > 9) return -1;
        octave = octave * 10 + (note[pos] - '0');
    }
    // MIDI: C4 = 60 → 八度 4 的 C
    return (octave + 1) * 12 + semitone;
}

} // namespace

float note_to_freq(const std::string& note) {
    const int midi = note_name_to_midi(note);
    if (midi < 0 || midi > 127) return 0.0f;
    return semitone_freq(midi);
}

Wave wave_from_name(const std::string& name) {
    if (name == "sine") return Wave::sine;
    if (name == "triangle") return Wave::triangle;
    if (name == "saw") return Wave::saw;
    if (name == "noise") return Wave::noise;
    return Wave::square;
}

bool percussion_spec(char token, ToneSpec& out) {
    switch (token) {
        case 'K':  // 底鼓：低频下扫
            out.wave = Wave::sine;
            out.freq = 120.0f;
            out.freq_end = 45.0f;
            out.dur = 0.14f;
            out.volume = 0.55f;
            out.release = 0.10f;
            return true;
        case 'S':  // 军鼓：噪声短促
            out.wave = Wave::noise;
            out.dur = 0.12f;
            out.volume = 0.35f;
            out.release = 0.09f;
            return true;
        case 'H':  // 踩镲：极短噪声
            out.wave = Wave::noise;
            out.dur = 0.04f;
            out.volume = 0.20f;
            out.release = 0.03f;
            return true;
        default:
            return false;
    }
}

} // namespace phos
