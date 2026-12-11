/*
 * Copyright (c) 2026 xieliwei
 * SPDX-License-Identifier: Apache-2.0
 *
 * Tiny Tapeout 1x1 electronic die: demoboard button + 7-seg.
 * Entropy is toy-grade: button interval, sync-chain disagreement bit, xorshift. Not crypto.
 */

`default_nettype none

// Metal4 dice artwork. Geometry is macros/dice_c*.gds. No ports.
// macros/dice_art.v is the same stub, for gate-level sim.
(* blackbox *) (* keep *) module dice_c0 (); endmodule
(* blackbox *) (* keep *) module dice_c1 (); endmodule
(* blackbox *) (* keep *) module dice_c2 (); endmodule
(* blackbox *) (* keep *) module dice_c3 (); endmodule
(* blackbox *) (* keep *) module dice_c4 (); endmodule
(* blackbox *) (* keep *) module dice_c5 (); endmodule
(* blackbox *) (* keep *) module dice_c6 (); endmodule
(* blackbox *) (* keep *) module dice_c7 (); endmodule
(* blackbox *) (* keep *) module dice_c8 (); endmodule
(* blackbox *) (* keep *) module dice_c9 (); endmodule

module tt_um_dice (
    input  wire [7:0] ui_in,    // Dedicated inputs
    output wire [7:0] uo_out,   // Dedicated outputs
    input  wire [7:0] uio_in,   // IOs: Input path
    output wire [7:0] uio_out,  // IOs: Output path
    output wire [7:0] uio_oe,   // IOs: Enable path (active high: 0=input, 1=output)
    input  wire       ena,      // TT design select. Unused here.
    input  wire       clk,      // clock
    input  wire       rst_n     // reset_n - low to reset
);

  // Unused bidirectional bus (inputs).
  assign uio_out = 8'h00;
  assign uio_oe  = 8'h00;

  // ui[0]: active-low roll button (0 = pressed). Other ui_* unused.
  wire btn_async = ui_in[0];

  // 1_000_000 clocks per face: 10 Hz at the 10 MHz clock in info.yaml.
  // The harness uses that clock. 65536 clocks is 152 Hz there, and 1..6 reads as an 8.
  localparam [19:0] ANIM_DIV = 20'd999_999;

  localparam [1:0] ST_IDLE    = 2'd0;
  localparam [1:0] ST_ROLLING = 2'd1;
  localparam [1:0] ST_SETTLE  = 2'd2;

  // Sync chain: [0] samples async pin (may be metastable), [2:1] settled.
  // Meta entropy bit: disagreement between first two samples.
  reg [2:0] btn_sync;
  always @(posedge clk or negedge rst_n) begin
    if (!rst_n)
      btn_sync <= 3'b111;  // released (active-low button high)
    else
      btn_sync <= {btn_sync[1:0], btn_async};
  end

  wire btn_pressed = ~btn_sync[1];
  wire meta_bit    = btn_sync[1] ^ btn_sync[0];

  reg btn_prev;
  wire press_edge   = btn_pressed & ~btn_prev;
  wire release_edge = ~btn_pressed & btn_prev;

  reg [1:0]  state;
  reg [15:0] lfsr;
  reg [15:0] interval_cnt;
  reg [19:0] anim_cnt;
  reg [2:0]  anim_face;  // 1..6 while animating
  reg [2:0]  result;     // 0 = blank idle after reset; else last roll 1..6
  reg        rolling_dp; // DP on while rolling / settling

  // 16-bit xorshift, then XOR the mix word (button timing + meta bit).
  // All-zero sticks, and settle would not finish. Substitute a nonzero word.
  function automatic [15:0] mix16;
    input [15:0] x;
    input [15:0] mix;
    reg   [15:0] y;
    begin
      y = (x == 16'h0000) ? 16'hA5A5 : x;
      y = y ^ (y << 7);
      y = y ^ (y >> 9);
      y = y ^ (y << 8);
      y = y ^ mix;
      mix16 = (y == 16'h0000) ? 16'h5A5A : y;
    end
  endfunction

  wire [15:0] entropy_mix = {interval_cnt[11:0], meta_bit, btn_pressed, press_edge, release_edge};
  wire [15:0] lfsr_next   = mix16(lfsr, entropy_mix);
  wire [2:0]  cand        = lfsr_next[2:0];
  wire        cand_ok     = (cand >= 3'd1) && (cand <= 3'd6);

  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      btn_prev      <= 1'b0;
      state         <= ST_IDLE;
      lfsr          <= 16'hA5A5;  // nonzero seed; silicon has no X init
      interval_cnt  <= 16'h0000;
      anim_cnt      <= 20'd0;
      anim_face     <= 3'd1;
      result        <= 3'd0;      // blank after reset
      rolling_dp    <= 1'b0;
    end else begin
      btn_prev     <= btn_pressed;
      interval_cnt <= interval_cnt + 16'd1;

      case (state)
        ST_IDLE: begin
          rolling_dp <= 1'b0;
          if (press_edge) begin
            state      <= ST_ROLLING;
            lfsr       <= lfsr_next;
            anim_cnt   <= 20'd0;
            anim_face  <= 3'd1;
            rolling_dp <= 1'b1;
          end
        end

        ST_ROLLING: begin
          lfsr <= lfsr_next;
          if (anim_cnt >= ANIM_DIV) begin
            anim_cnt  <= 20'd0;
            anim_face <= (anim_face >= 3'd6) ? 3'd1 : (anim_face + 3'd1);
          end else begin
            anim_cnt <= anim_cnt + 16'd1;
          end

          if (release_edge) begin
            if (cand_ok) begin
              result     <= cand;
              state      <= ST_IDLE;
              rolling_dp <= 1'b0;
            end else begin
              state <= ST_SETTLE;
            end
          end
        end

        ST_SETTLE: begin
          // Rejection sampling: advance until cand in 1..6 (fair; rejects 0 and 7).
          lfsr <= lfsr_next;
          if (anim_cnt >= ANIM_DIV) begin
            anim_cnt  <= 20'd0;
            anim_face <= (anim_face >= 3'd6) ? 3'd1 : (anim_face + 3'd1);
          end else begin
            anim_cnt <= anim_cnt + 16'd1;
          end

          if (cand_ok) begin
            result     <= cand;
            state      <= ST_IDLE;
            rolling_dp <= 1'b0;
          end
        end

        default: begin
          state <= ST_IDLE;
        end
      endcase
    end
  end

  // Display face: blank (0) after reset until first roll; animation while active.
  wire [2:0] face =
      (state == ST_ROLLING || state == ST_SETTLE) ? anim_face : result;

  // Active-high common-cathode: uo[0]=A .. uo[6]=G, uo[7]=DP (TT demoboard).
  reg [6:0] seg;
  always @(*) begin
    case (face)
      3'd1:    seg = 7'b0000110;  // b c
      3'd2:    seg = 7'b1011011;  // a b d e g
      3'd3:    seg = 7'b1001111;  // a b c d g
      3'd4:    seg = 7'b1100110;  // b c f g
      3'd5:    seg = 7'b1101101;  // a c d f g
      3'd6:    seg = 7'b1111101;  // a c d e f g
      default: seg = 7'b0000000;  // blank (face == 0 or illegal)
    endcase
  end

  assign uo_out = {rolling_dp, seg};

  // Placed by src/config.json. No pins.
  (* keep *) dice_c0 art_c0 ();
  (* keep *) dice_c1 art_c1 ();
  (* keep *) dice_c2 art_c2 ();
  (* keep *) dice_c3 art_c3 ();
  (* keep *) dice_c4 art_c4 ();
  (* keep *) dice_c5 art_c5 ();
  (* keep *) dice_c6 art_c6 ();
  (* keep *) dice_c7 art_c7 ();
  (* keep *) dice_c8 art_c8 ();
  (* keep *) dice_c9 art_c9 ();

  wire _unused = &{ena, uio_in, ui_in[7:1], 1'b0};

endmodule
