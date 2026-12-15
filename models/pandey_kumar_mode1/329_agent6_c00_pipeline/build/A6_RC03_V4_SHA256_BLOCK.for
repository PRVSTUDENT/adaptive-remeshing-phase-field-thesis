      INTEGER*8 FUNCTION IROTR32(V, N)
C     Rotate the low 32 bits of V right by N (1..31).
      INTEGER*8 V, MK
      INTEGER N
      MK = ISHFT(1_8, 32) - 1_8
      IROTR32 = IAND(IOR(ISHFT(V, -N), ISHFT(V, 32 - N)), MK)
      RETURN
      END
      INTEGER*8 FUNCTION ISHR32(V, N)
      INTEGER*8 V, MK
      INTEGER N
      MK = ISHFT(1_8, 32) - 1_8
      ISHR32 = IAND(ISHFT(V, -N), MK)
      RETURN
      END
      SUBROUTINE ISHA256_COMP(BUF, NWB, HH)
C     Compress NWB (64 or 128) bytes of BUF into the 8 state words HH.
      INTEGER*8 HH(8)
      INTEGER*1 BUF(*)
      INTEGER NWB
      INTEGER*8 A,B,C,D,E,F,G,HC,T1,T2
      INTEGER*8 S0,S1,CH,MJ,IV,MK,W(64),K(64)
      INTEGER*8 IROTR32, ISHR32
      INTEGER I, J, K0
      DATA K /
     1 1116352408_8, 1899447441_8, 3049323471_8, 3921009573_8,
     2 961987163_8, 1508970993_8, 2453635748_8, 2870763221_8,
     3 3624381080_8, 310598401_8, 607225278_8, 1426881987_8,
     4 1925078388_8, 2162078206_8, 2614888103_8, 3248222580_8,
     5 3835390401_8, 4022224774_8, 264347078_8, 604807628_8,
     6 770255983_8, 1249150122_8, 1555081692_8, 1996064986_8,
     7 2554220882_8, 2821834349_8, 2952996808_8, 3210313671_8,
     8 3336571891_8, 3584528711_8, 113926993_8, 338241895_8,
     9 666307205_8, 773529912_8, 1294757372_8, 1396182291_8,
     A 1695183700_8, 1986661051_8, 2177026350_8, 2456956037_8,
     B 2730485921_8, 2820302411_8, 3259730800_8, 3345764771_8,
     C 3516065817_8, 3600352804_8, 4094571909_8, 275423344_8,
     D 430227734_8, 506948616_8, 659060556_8, 883997877_8,
     E 958139571_8, 1322822218_8, 1537002063_8, 1747873779_8,
     F 1955562222_8, 2024104815_8, 2227730452_8, 2361852424_8,
     G 2428436474_8, 2756734187_8, 3204031479_8, 3329325298_8 /
      MK = ISHFT(1_8, 32) - 1_8
      DO K0=1,NWB,64
        DO I=1,16
          IV = 0
          DO J=1,4
            IV = IV * 256 + MOD(INT(BUF(K0-1+(I-1)*4+J), 8) + 256, 256)
          ENDDO
          W(I) = IV
        ENDDO
        DO I=17,64
          S0 = IEOR(IEOR(IROTR32(W(I-15),7), IROTR32(W(I-15),18)),
     1              ISHR32(W(I-15),3))
          S1 = IEOR(IEOR(IROTR32(W(I-2),17), IROTR32(W(I-2),19)),
     1              ISHR32(W(I-2),10))
          W(I) = IAND(W(I-16) + S0 + W(I-7) + S1, MK)
        ENDDO
        A = HH(1)
        B = HH(2)
        C = HH(3)
        D = HH(4)
        E = HH(5)
        F = HH(6)
        G = HH(7)
        HC = HH(8)
        DO I=1,64
          S1 = IEOR(IEOR(IROTR32(E,6), IROTR32(E,11)), IROTR32(E,25))
          CH = IAND(IEOR(IAND(E,F), IAND(IEOR(E,MK), G)), MK)
          T1 = IAND(HC + S1 + CH + K(I) + W(I), MK)
          S0 = IEOR(IEOR(IROTR32(A,2), IROTR32(A,13)), IROTR32(A,22))
          MJ = IAND(IEOR(IEOR(IAND(A,B), IAND(A,C)), IAND(B,C)), MK)
          T2 = IAND(S0 + MJ, MK)
          HC = G
          G = F
          F = E
          E = IAND(D + T1, MK)
          D = C
          C = B
          B = A
          A = IAND(T1 + T2, MK)
        ENDDO
        HH(1) = IAND(HH(1) + A, MK)
        HH(2) = IAND(HH(2) + B, MK)
        HH(3) = IAND(HH(3) + C, MK)
        HH(4) = IAND(HH(4) + D, MK)
        HH(5) = IAND(HH(5) + E, MK)
        HH(6) = IAND(HH(6) + F, MK)
        HH(7) = IAND(HH(7) + G, MK)
        HH(8) = IAND(HH(8) + HC, MK)
      ENDDO
      RETURN
      END
      SUBROUTINE ISHA256_FILE(FNAME, HEX, IERR)
C     SHA-256 over the EXACT bytes of FNAME.  HEX = 64 upper-case hex.
      INCLUDE 'ABA_PARAM.INC'
      CHARACTER*(*) FNAME
      CHARACTER*64 HEX
      INTEGER IERR
      INTEGER*8 HH(8), BITLEN
      INTEGER*1 BUF(128)
      INTEGER*1 B1
      INTEGER NSZ, IOS, NB, I, J, NW
      HEX = ' '
      IERR = 0
      INQUIRE(FILE=FNAME, SIZE=NSZ, IOSTAT=IOS)
      IF (IOS .NE. 0 .OR. NSZ .LT. 0) THEN
        IERR = 1
        RETURN
      ENDIF
      OPEN(UNIT=96, FILE=FNAME, ACCESS='STREAM', FORM='UNFORMATTED',
     1     STATUS='OLD', ACTION='READ', IOSTAT=IOS)
      IF (IOS .NE. 0) THEN
        IERR = 2
        RETURN
      ENDIF
      HH(1) = 1779033703_8
      HH(2) = 3144134277_8
      HH(3) = 1013904242_8
      HH(4) = 2773480762_8
      HH(5) = 1359893119_8
      HH(6) = 2600822924_8
      HH(7) = 528734635_8
      HH(8) = 1541459225_8
      NB = NSZ
   10 CONTINUE
      IF (NB .GE. 64) THEN
        READ(96, IOSTAT=IOS) (BUF(I), I=1,64)
        IF (IOS .NE. 0) THEN
          IERR = 3
          CLOSE(96)
          RETURN
        ENDIF
        CALL ISHA256_COMP(BUF, 64, HH)
        NB = NB - 64
        GO TO 10
      ENDIF
      DO I=1,128
        BUF(I) = 0
      ENDDO
      DO I=1,NB
        READ(96, IOSTAT=IOS) B1
        BUF(I) = B1
      ENDDO
      BUF(NB+1) = -128
      NW = 64
      IF (NB .GE. 56) NW = 128
      BITLEN = INT(NSZ, 8) * 8_8
      DO I=1,8
        BUF(NW-8+I) = INT(IAND(ISHFT(BITLEN, -8*(8-I)), 255_8), 1)
      ENDDO
      CALL ISHA256_COMP(BUF, NW, HH)
      CLOSE(96)
      DO I=1,8
        CALL IHEX32(HH(I), HEX(8*(I-1)+1:8*I))
      ENDDO
      RETURN
      END
      SUBROUTINE IHEX32(V, HX)
      INTEGER*8 V
      CHARACTER*8 HX
      INTEGER I, J, IV
      CHARACTER*1 DIG(16)
      DATA DIG / '0','1','2','3','4','5','6','7','8','9',
     1           'A','B','C','D','E','F' /
      DO I=1,8
        J = 9 - I
        IV = INT(IAND(ISHFT(V, -4*(I-1)), 15_8), 4)
        HX(J:J) = DIG(IV+1)
      ENDDO
      RETURN
      END
