/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Cold power-on using the sibling machine's normal U36 and raw IEC APIs. */
#define main input_smoke_main
#include "1986_input_smoke.c"
#undef main
static int shell_ready(void) {
    return byte(0xf3e0) == 2 && !byte(0xf184) &&
           byte(slots+1) == 4 && byte(slots+2) == 2;
}

/* Read logical VDC addresses through its register interface on a copy. The
 * live editor's update address, VRAM and register selection stay untouched. */
static void read_vdc_screen(unsigned address, unsigned char *cells) {
    Vdc *vdc = malloc(sizeof(*vdc));
    require(vdc != NULL, "allocate VDC snapshot");
    *vdc = machine->vdc;
    vdc_write_index(vdc, 18);
    vdc_write_data(vdc, address >> 8);
    vdc_write_index(vdc, 19);
    vdc_write_data(vdc, address & 255);
    vdc_write_index(vdc, 31);
    for (unsigned i = 0; i < 2000; ++i) cells[i] = vdc_read_data(vdc);
    free(vdc);
}

static bool yellow_screens(void) {
    return machine->vic.border_color == 7 && machine->vic.bg_color[0] == 7 &&
           machine->vdc.regs[26] == 0x0d;
}

static void check_ink(void) {
    unsigned char cells[2000];
    unsigned bank = (machine->mem.pla_data >> 1) & 1;
    for (unsigned i = 0; i < 1000; ++i)
        require(machine->mem.color_ram[bank * 1024 + i] == 0, "black VIC text");
    if (machine->vdc.regs[25] & 0x40) {
        read_vdc_screen(machine->vdc.attribute_adr, cells);
        for (unsigned i = 0; i < sizeof(cells); ++i)
            require((cells[i] & 15) == 0, "black VDC text");
    }
}

static bool has_rom_notice(bool columns80) {
    const char text[] = "SCHEDOVR FROM U36";
    unsigned char cells[2000];
    if (columns80) read_vdc_screen(machine->vdc.screen_adr, cells);
    else memcpy(cells, machine->mem.ram + 0x0400, 1000);
    unsigned limit = columns80 ? 2000 : 1000;
    for (unsigned i = 0; i + sizeof(text) - 1 <= limit; ++i) {
        unsigned j = 0;
        while (j < sizeof(text) - 1 &&
               (cells[i+j] & 0x3f) == (text[j] & 0x3f)) ++j;
        if (j == sizeof(text) - 1) return true;
    }
    return false;
}

int main(int argc, char **argv)
{
    require(argc == 11, "usage: smoke MACHINE_ROMS DRIVE_ROM D81 SLOTS CONSOLE U36_OR_DASH PRIMARY SCHEDOVR_PRG MODE COLUMNS");
    Config config;
    config_set_defaults(&config);
    bool columns80 = strcmp(argv[10], "80") == 0;
    bool matched = strcmp(argv[9], "schedovr") == 0;
    bool cold_hook = matched || strcmp(argv[9], "mismatch") == 0;
    config.col_mode_80 = columns80;
    config.real_disk_drive = true;
    config.drive_type = 1581;
    slots = strtoul(argv[4], NULL, 0);
    unsigned console = strtoul(argv[5], NULL, 0);
    bool rom = strcmp(argv[6], "-") != 0;

    machine = calloc(1, sizeof(*machine));
    require(machine != NULL, "allocate machine");
    c128_init(machine, &config);
    require(mem_load_c128_roms(&machine->mem, argv[1]), "machine ROMs");
    require(drive1581_load_rom(&machine->real1581[0], argv[2]), "drive ROM");
    if (rom) require(mem_attach_u36(&machine->mem, argv[6]), "U36 image");
    require(!drive_attach_disk(&machine->drive, argv[3]), "attach system disk");
    machine->col_mode_80 = columns80;
    require(c128_configure_real_drives(machine), "configure IEC drive");
    c128_power_cycle(machine);

    unsigned char primary[0xd400];
    FILE *file = fopen(argv[7], "rb");
    require(file && fread(primary, 1, sizeof(primary), file) == sizeof(primary) &&
            fgetc(file) == EOF, "expected primary image");
    fclose(file);
    unsigned char secondary[0x10000];
    file = fopen(argv[8], "rb");
    require(file != NULL, "expected SCHEDOVR");
    size_t size = fread(secondary, 1, sizeof(secondary), file);
    require(size > 2 && fgetc(file) == EOF, "invalid SCHEDOVR");
    fclose(file);
    unsigned base = secondary[0] | ((unsigned)secondary[1] << 8);
    require(base + size - 2 <= 0x10000, "bank-1 comparison bounds");
    unsigned bp = c128_debug_breakpoint_add(machine, C128_DEBUG_CPU_8502, 0x1c00);
    require(bp != 0, "stage-1 breakpoint");
    bool checked = false;
    unsigned palette_frame = 0;
    bool early_ink_checked = false;
    for (unsigned frame = 0; frame < 30000; ++frame) {
        if (!checked && memcmp(machine->mem.ram + 0xf050, "S0OK", 4)) {
            if (yellow_screens()) {
                require(cold_hook, "unexpected ROM palette on ordinary disk boot");
                if (!palette_frame) palette_frame = frame;
            }
            if (palette_frame && !early_ink_checked && frame >= palette_frame + 10) {
                require(yellow_screens(), "palette persisted during firmware boot");
                check_ink();
                early_ink_checked = true;
                printf("both displays black on yellow before primary handoff (frame %u)\n", palette_frame);
            }
        }
        if (!checked && c128_debug_take_stop(machine, NULL, NULL) == C128_DEBUG_STOP_BREAKPOINT) {
            if (!memcmp(machine->mem.ram+0xf050, "S0OK", 4)) {
                require(early_ink_checked == cold_hook, "early ROM palette");
                if (cold_hook) require(yellow_screens(), "ROM palette at stage 1");
                require(has_rom_notice(columns80) == matched, "confirmed ROM source notice");
                require(!memcmp(machine->mem.ram+0x1c00, primary, sizeof(primary)),
                        "bank 0 differs from native primary sectors");
                require(!memcmp(machine->mem.ram+0x10000+base, secondary+2, size-2),
                        "bank 1 differs from final disk SCHEDOVR");
                require(c128_debug_breakpoint_remove(machine, bp), "remove breakpoint");
                checked = true;
            }
            c128_debug_continue(machine);
        }
        if (shell_ready()) {
            printf("frames from reset to shell input: %d\n", machine->frames_since_reset);
            break;
        }
        frames(1);
        if (frame % 2500 == 0) {
            printf("frame %u PC %04X boot %.4s/%u startup %u\n", frame,
                   machine->cpu.pc, machine->mem.ram+0xf050, byte(0xf05d), byte(0xf3e0));
            fflush(stdout);
        }
    }
    require(checked, "observed both banks at stage-1 entry");
    require(shell_ready(), "shell input");
    unsigned before = byte(0xf17e);
    text("cat /hello");
    key(SDL_SCANCODE_RETURN);
    wait_byte(0xf17e, (before + 1) & 255, "cat completion");
    for (unsigned n = 0; n < 10000 && !shell_ready(); ++n) frames(1);
    require(shell_ready() && !byte(0xf17a), "cat exit and shell ready");
    int found = 0;
    for (unsigned i = 0; i + 11 <= 0x555; ++i)
        if (!memcmp(machine->mem.ram + console + i, "HELLO UDEKS", 11)) found = 1;
    if (!found)
        for (unsigned i = 0; i < 21; ++i)
            fprintf(stderr, "%.*s\n", 64, (char *)machine->mem.ram + console + i*65);
    require(found, "file contents in console");
    puts("PASS disk-loaded cat /hello through the keyboard");
    free(machine);
    return 0;
}
